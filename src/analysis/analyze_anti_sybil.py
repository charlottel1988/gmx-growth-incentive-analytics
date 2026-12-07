"""
Module 4: Anti-Sybil, Self-Referral & Rebate Leakage Detection.
Identifies and quantifies exact USD subsidy leakage on GMX v2 Arbitrum (2026-06 to 2026-11):
1. SELF_REFERRAL_EXACT       : trader address == affiliate address (exact on-chain match)
2. DEDICATED_1TO1_PROXY_WHALE: affiliate has only 1 unique trader with >=$100K volume (strong multi-wallet self-referral proxy)
3. CAPTIVE_AFFILIATE         : <=2 traders, single trader accounts for >=95% of affiliate volume & >=$100K
4. BURST_WASH_SUSPECT        : <=2 active days, >=$500K volume, >=60% volume in a single hour
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "gmx_growth.duckdb"
REPORT_DIR = ROOT / "reports"
FIG_DIR = REPORT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def run() -> dict:
    con = duckdb.connect(str(DB_PATH), read_only=True)

    df_flag = con.execute("""
        SELECT
            risk_flag,
            COUNT(*) AS trader_count,
            SUM(volume_usd) AS volume_usd,
            SUM(discounts_usd) AS discounts_usd,
            SUM(affiliate_rewards_usd) AS affiliate_rewards_usd,
            SUM(total_payout_usd) AS total_payout_usd
        FROM ads_sybil_audit
        GROUP BY 1
        ORDER BY total_payout_usd DESC
    """).df()

    df_top_self = con.execute("""
        SELECT
            trader,
            affiliate,
            referral_code_decoded,
            risk_flag,
            active_days,
            volume_usd,
            discounts_usd,
            affiliate_rewards_usd,
            total_payout_usd
        FROM ads_sybil_audit
        WHERE risk_flag != 'CLEAN_ORGANIC'
        ORDER BY total_payout_usd DESC
        LIMIT 15
    """).df()

    # Monthly self-referral / suspect leakage trend
    df_monthly = con.execute("""
        SELECT
            CAST(t.month_utc AS VARCHAR) AS month_utc,
            SUM(t.total_referral_payout_usd) AS total_payout_usd,
            SUM(CASE WHEN a.risk_flag = 'SELF_REFERRAL_EXACT' THEN t.total_referral_payout_usd ELSE 0 END) AS self_ref_payout_usd,
            SUM(CASE WHEN a.risk_flag != 'CLEAN_ORGANIC' THEN t.total_referral_payout_usd ELSE 0 END) AS all_suspect_payout_usd
        FROM dwd_trader_hourly t
        JOIN ads_sybil_audit a ON t.trader = a.trader
        GROUP BY 1
        ORDER BY 1
    """).df()

    con.close()

    tot_traders = int(df_flag["trader_count"].sum())
    tot_vol = float(df_flag["volume_usd"].sum())
    tot_payout = float(df_flag["total_payout_usd"].sum())

    self_row = df_flag[df_flag["risk_flag"] == "SELF_REFERRAL_EXACT"]
    self_n = int(self_row["trader_count"].sum())
    self_vol = float(self_row["volume_usd"].sum())
    self_payout = float(self_row["total_payout_usd"].sum())

    susp_df = df_flag[df_flag["risk_flag"] != "CLEAN_ORGANIC"]
    susp_n = int(susp_df["trader_count"].sum())
    susp_vol = float(susp_df["volume_usd"].sum())
    susp_payout = float(susp_df["total_payout_usd"].sum())

    # Chart 4: Anti-Sybil & Rebate Leakage Dashboard
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))
    fig.suptitle("GMX v2 Arbitrum — Referral Rebate Abuse & Subsidy Leakage Audit (2026-06 to 2026-11)", fontsize=12.5, fontweight="bold")

    # Panel 1: Payout Breakdown by Risk Flag
    ax = axes[0]
    plot_f = df_flag.sort_values("total_payout_usd", ascending=True)
    colors = ["#22c55e" if f == "CLEAN_ORGANIC" else "#ef4444" if f == "SELF_REFERRAL_EXACT" else "#f97316" for f in plot_f["risk_flag"]]
    ax.barh(plot_f["risk_flag"], plot_f["total_payout_usd"] / 1e3, color=colors, alpha=0.88)
    ax.set_xlabel("6-Month Referral Payout (Rebates + Discounts, $K)")
    ax.set_title("Subsidy Payout by Risk Category")
    for i, (_, r) in enumerate(plot_f.iterrows()):
        pct = r["total_payout_usd"] / tot_payout * 100 if tot_payout > 0 else 0
        ax.text(r["total_payout_usd"] / 1e3, i, f" ${r['total_payout_usd']/1e3:,.1f}K ({pct:.1f}%, n={int(r['trader_count'])})", va="center", fontsize=8.5)

    # Panel 2: Monthly Leakage Share Trend
    ax = axes[1]
    ms = [m[:7] for m in df_monthly["month_utc"]]
    x = np.arange(len(ms))
    self_pct = df_monthly["self_ref_payout_usd"] / df_monthly["total_payout_usd"].replace(0, np.nan) * 100
    all_pct = df_monthly["all_suspect_payout_usd"] / df_monthly["total_payout_usd"].replace(0, np.nan) * 100
    ax.bar(x, all_pct, width=0.5, color="#fb923c", alpha=0.75, label="All Suspect Leakage % (Self + 1-to-1 Proxy + Captive + Burst)")
    ax.bar(x, self_pct, width=0.5, color="#dc2626", alpha=0.90, label="Exact Self-Referral Only % (trader == affiliate)")
    ax.set_xticks(x)
    ax.set_xticklabels(ms, fontsize=9)
    ax.set_ylabel("Share of Total Monthly Referral Payout (%)")
    ax.set_title("Monthly Rebate Subsidy Leakage Rate")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(axis="y", alpha=0.25)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG_DIR / "fig04_anti_sybil_leakage.png", dpi=180)
    plt.close(fig)

    # Write Markdown Report
    md = [
        "# Anti-Sybil, Self-Referral & Rebate Leakage Report (`ANTI_SYBIL_LEAKAGE_REPORT.md`)",
        "",
        "> **Honest Methodology Note**: On-chain addresses do not carry KYC labels. Therefore, we strictly separate **Deterministic Exact Self-Referrals** (`trader == affiliate`, 100% certain) from **Behavioral Risk Flags** (1-to-1 dedicated whale proxies, captive affiliates, and single-hour burst wash patterns) that require ops/risk review before clawback.",
        "",
        "## 1. Executive Leakage Summary (2026-06 to 2026-11)",
        "",
        "| Risk Category | Traders | Trader Share | 6M Volume ($M) | Rebates ($K) | Discounts ($K) | Total Payout ($K) | Payout Share |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, r in df_flag.iterrows():
        md.append(
            f"| `{r['risk_flag']}` | {int(r['trader_count']):,} | {r['trader_count']/tot_traders*100:.2f}% | "
            f"${r['volume_usd']/1e6:,.2f}M | ${r['affiliate_rewards_usd']/1e3:,.1f}K | "
            f"${r['discounts_usd']/1e3:,.1f}K | ${r['total_payout_usd']/1e3:,.1f}K | "
            f"**{r['total_payout_usd']/tot_payout*100:.2f}%** |"
        )

    md += [
        "",
        "## 2. Key Risk Findings & Rule Recommendations",
        "",
        f"- **Exact Self-Referral (`trader == affiliate`)**: `{self_n:,}` addresses (`{self_n/tot_traders*100:.2f}%` of referred traders) generated `${self_vol/1e6:,.2f}M` in volume and captured **`${self_payout:,.2f}`** (`{self_payout/tot_payout*100:.2f}%` of all referral subsidies). Blocking `trader == affiliate` at the smart-contract or settlement layer is zero-false-positive and immediately recovers this leakage.",
        f"- **Combined Suspect Leakage (Exact + 1-to-1 Dedicated Proxy + Captive + Burst)**: `{susp_n:,}` addresses (`{susp_n/tot_traders*100:.2f}%` of traders) accounted for **`${susp_payout:,.2f}`** (**`{susp_payout/tot_payout*100:.2f}%`** of total referral payouts).",
        "- **Actionable Exchange Risk Controls**:",
        "  1. **Hard Rule (Zero FP)**: Disable affiliate rebate payouts when `trader_address == affiliate_address`.",
        "  2. **Tier-2/3 Minimum Diversity Gate**: Require `>= 5` independent funded traders with max single-trader volume share `<= 70%` to qualify for Partner Tier rebates (neutralizes 1-to-1 captive proxy wallets).",
        "  3. **Delayed Rebate Settlement + Funding-Graph Check**: Hold affiliate payouts >`$5,000/week` for 48h T+2 review to flag same-funder clusters.",
        "",
        "## 3. Top 10 Highest-Leakage Flagged Cases (Anonymized)",
        "",
        "| Rank | Trader | Risk Flag | Code | Active Days | Volume ($M) | Total Payout ($K) |",
        "| ---: | --- | --- | --- | ---: | ---: | ---: |",
    ]
    for idx, (_, r) in enumerate(df_top_self.head(10).iterrows(), 1):
        addr = f"`{r['trader'][:6]}...{r['trader'][-4:]}`"
        code = str(r["referral_code_decoded"] or "")[:18]
        md.append(
            f"| {idx} | {addr} | `{r['risk_flag']}` | `{code}` | {int(r['active_days'])} | "
            f"${r['volume_usd']/1e6:,.2f}M | ${r['total_payout_usd']/1e3:,.2f}K |"
        )

    md += [
        "",
        "![Anti-Sybil Leakage](figures/fig04_anti_sybil_leakage.png)",
    ]
    (REPORT_DIR / "ANTI_SYBIL_LEAKAGE_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    metrics = {
        "total_referred_traders": tot_traders,
        "total_payout_usd": round(tot_payout, 2),
        "exact_self_ref_traders": self_n,
        "exact_self_ref_payout_usd": round(self_payout, 2),
        "exact_self_ref_payout_share": round(self_payout / tot_payout, 4) if tot_payout > 0 else 0.0,
        "all_suspect_traders": susp_n,
        "all_suspect_payout_usd": round(susp_payout, 2),
        "all_suspect_payout_share": round(susp_payout / tot_payout, 4) if tot_payout > 0 else 0.0,
    }
    print("[ANTI_SYBIL]", json.dumps(metrics))
    return metrics


if __name__ == "__main__":
    run()
