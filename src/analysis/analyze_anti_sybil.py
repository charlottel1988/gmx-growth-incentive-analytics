"""
Module 4 (Audit-Hardened): Self-Referral & Referral Risk-Signal Audit (P0-6).
- Deterministic rule: `SELF_REFERRAL_SAME_ADDRESS` (trader == affiliate). Note: GMX v2 smart
  contracts do not block self-referrals on-chain; therefore this is reported as a policy/cost-efficiency
  finding rather than an assertion of contract violation.
- Heuristic rules (`MANUAL_REVIEW_*`): signals requiring human ops/risk review, NOT confirmed fraud.
- Baseline unflagged group renamed to `NO_RULE_HIT` (never implies proven clean/organic).
- Distinguishes Risk-Associated Payout vs Confirmed Fraud Loss (N/A without KYC/manual review)
  vs Potential Policy-Recoverable Payout, plus threshold sensitivity ($50K / $100K / $500K).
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

    # Threshold sensitivity for 1-to-1 proxy heuristic ($50K / $100K / $500K)
    sens_rows = []
    for thr in [50_000, 100_000, 500_000]:
        cnt, pay = con.execute(f"""
            SELECT COUNT(*), COALESCE(SUM(total_payout_usd), 0)
            FROM ads_sybil_audit
            WHERE NOT is_self_referral AND affiliate_unique_traders = 1 AND volume_usd >= {thr}
        """).fetchone()
        sens_rows.append({"threshold_usd": thr, "flagged_traders": int(cnt), "associated_payout_usd": float(pay)})

    df_review = con.execute("""
        SELECT
            trader,
            affiliate,
            referral_code_decoded,
            risk_flag,
            active_days,
            affiliate_unique_traders,
            volume_usd,
            total_payout_usd
        FROM ads_sybil_audit
        WHERE risk_flag != 'NO_RULE_HIT'
        ORDER BY total_payout_usd DESC
        LIMIT 10
    """).df()

    df_monthly = con.execute("""
        SELECT
            CAST(t.month_utc AS VARCHAR) AS month_utc,
            SUM(t.total_referral_payout_usd) AS total_payout_usd,
            SUM(CASE WHEN a.risk_flag = 'SELF_REFERRAL_SAME_ADDRESS' THEN t.total_referral_payout_usd ELSE 0 END) AS self_ref_payout_usd,
            SUM(CASE WHEN a.risk_flag != 'NO_RULE_HIT' THEN t.total_referral_payout_usd ELSE 0 END) AS all_flagged_payout_usd
        FROM dwd_trader_hourly t
        JOIN ads_sybil_audit a ON t.trader = a.trader
        GROUP BY 1
        ORDER BY 1
    """).df()

    con.close()

    tot_traders = int(df_flag["trader_count"].sum())
    tot_payout = float(df_flag["total_payout_usd"].sum())

    self_row = df_flag[df_flag["risk_flag"] == "SELF_REFERRAL_SAME_ADDRESS"]
    self_n = int(self_row["trader_count"].sum())
    self_vol = float(self_row["volume_usd"].sum())
    self_payout = float(self_row["total_payout_usd"].sum())
    self_rebate_only = float(self_row["affiliate_rewards_usd"].sum())

    flagged_df = df_flag[df_flag["risk_flag"] != "NO_RULE_HIT"]
    flagged_n = int(flagged_df["trader_count"].sum())
    flagged_payout = float(flagged_df["total_payout_usd"].sum())

    # Chart 4
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))
    fig.suptitle("GMX v2 Arbitrum — Self-Referral & Manual-Review Risk Signal Audit (2026-06 to 2026-11)", fontsize=12.5, fontweight="bold")

    ax = axes[0]
    plot_f = df_flag.sort_values("total_payout_usd", ascending=True)
    colors = ["#22c55e" if f == "NO_RULE_HIT" else "#ef4444" if f == "SELF_REFERRAL_SAME_ADDRESS" else "#f97316" for f in plot_f["risk_flag"]]
    ax.barh(plot_f["risk_flag"], plot_f["total_payout_usd"] / 1e3, color=colors, alpha=0.88)
    ax.set_xlabel("6-Month Referral Payout (Rebates + Discounts, $K)")
    ax.set_title("Risk-Associated Subsidy Payout by Signal Category")
    for i, (_, r) in enumerate(plot_f.iterrows()):
        pct = r["total_payout_usd"] / tot_payout * 100 if tot_payout > 0 else 0
        ax.text(r["total_payout_usd"] / 1e3, i, f" ${r['total_payout_usd']/1e3:,.1f}K ({pct:.1f}%, n={int(r['trader_count'])})", va="center", fontsize=8)

    ax = axes[1]
    ms = [m[:7] for m in df_monthly["month_utc"]]
    x = np.arange(len(ms))
    self_pct = df_monthly["self_ref_payout_usd"] / df_monthly["total_payout_usd"].replace(0, np.nan) * 100
    all_pct = df_monthly["all_flagged_payout_usd"] / df_monthly["total_payout_usd"].replace(0, np.nan) * 100
    ax.bar(x, all_pct, width=0.5, color="#fb923c", alpha=0.75, label="All Risk-Signal Associated Payout %")
    ax.bar(x, self_pct, width=0.5, color="#dc2626", alpha=0.90, label="Same-Address Self-Referral Only %")
    ax.set_xticks(x)
    ax.set_xticklabels(ms, fontsize=9)
    ax.set_ylabel("Share of Monthly Referral Payout (%)")
    ax.set_title("Monthly Risk-Associated Payout Share")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(axis="y", alpha=0.25)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG_DIR / "fig04_anti_sybil_leakage.png", dpi=180)
    plt.close(fig)

    # Write Audit-Hardened Markdown Report
    md = [
        "# Self-Referral & Referral Risk-Signal Audit (`ANTI_SYBIL_LEAKAGE_REPORT.md`)",
        "",
        "> **Strict Methodological & Legal Boundary (P0-6)**:",
        "> - On-chain addresses lack KYC / ground-truth fraud labels; **no precision, recall, or confirmed fraud loss is fabricated here**.",
        "> - `SELF_REFERRAL_SAME_ADDRESS` (`trader == affiliate`) is deterministic on-chain, **but GMX v2 smart contracts do not prohibit self-referral on-chain**. It is reported as a **subsidy efficiency / policy design finding**, not an accusation of rule violation.",
        "> - All `MANUAL_REVIEW_*` categories are **behavioral screening signals** pending human ops review (e.g., an institutional desk or VIP trader may legitimately use a dedicated sub-account/code). Unflagged addresses are labeled `NO_RULE_HIT` (not proven organic).",
        "",
        "## 1. Risk-Associated Payout Breakdown (2026-06 to 2026-11)",
        "",
        "| Signal Category | Evidence Level | Traders | 6M Volume ($M) | Rebates ($K) | Discounts ($K) | Associated Payout ($K) | Share |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    ev_map = {
        "NO_RULE_HIT": "Unflagged",
        "SELF_REFERRAL_SAME_ADDRESS": "Deterministic address match (policy review)",
        "MANUAL_REVIEW_1TO1_PROXY": "Heuristic signal (manual review)",
        "MANUAL_REVIEW_CAPTIVE_AFFILIATE": "Heuristic signal (manual review)",
        "MANUAL_REVIEW_BURST_VOLUME": "Heuristic signal (manual review)",
    }
    for _, r in df_flag.iterrows():
        md.append(
            f"| `{r['risk_flag']}` | {ev_map.get(r['risk_flag'], '')} | {int(r['trader_count']):,} | "
            f"${r['volume_usd']/1e6:,.2f}M | ${r['affiliate_rewards_usd']/1e3:,.1f}K | "
            f"${r['discounts_usd']/1e3:,.1f}K | ${r['total_payout_usd']/1e3:,.1f}K | "
            f"**{r['total_payout_usd']/tot_payout*100:.2f}%** |"
        )

    md += [
        "",
        "## 2. Accounting Distinction: Associated Payout vs. Confirmed Loss vs. Policy-Recoverable",
        "",
        f"- **Risk-Associated Subsidy Payout (All Flagged Signals)**: `${flagged_payout:,.2f}` (`{flagged_payout/tot_payout*100:.2f}%` of `${tot_payout:,.2f}` across `{flagged_n}` addresses).",
        f"- **Same-Address Self-Referral Associated Payout**: `${self_payout:,.2f}` (`{self_payout/tot_payout*100:.2f}%`, of which affiliate rebate portion = `${self_rebate_only:,.2f}`).",
        "- **Confirmed Fraud / Policy-Violation Loss**: **N/A (0% confirmed without protocol policy enforcement & manual KYC/funding-graph audit)**.",
        f"- **Upper-Bound Policy-Recoverable (if protocol adopts a prospective `trader != affiliate` rebate rule)**: Up to `${self_rebate_only:,.2f}` in affiliate rebates over a comparable 6-month window (subject to behavioral adaptation such as multi-wallet splitting).",
        "",
        "## 3. Heuristic Threshold Sensitivity (`MANUAL_REVIEW_1TO1_PROXY`)",
        "",
        "| Volume Threshold | Flagged Traders | Associated Payout ($K) | Share of Total Payout |",
        "| ---: | ---: | ---: | ---: |",
    ]
    for sr in sens_rows:
        md.append(
            f"| `>= ${sr['threshold_usd']:,}` | `{sr['flagged_traders']}` | `${sr['associated_payout_usd']/1e3:,.1f}K` | `{sr['associated_payout_usd']/tot_payout*100:.2f}%` |"
        )

    md += [
        "",
        "## 4. Anonymized Manual-Review Queue Sample (Top 10 by Associated Payout)",
        "",
        "| Rank | Trader (Masked) | Signal | Code | Active Days | Affiliate Unique Traders | Volume ($M) | Associated Payout ($K) |",
        "| ---: | --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for idx, (_, r) in enumerate(df_review.iterrows(), 1):
        addr = f"`{r['trader'][:6]}...{r['trader'][-4:]}`"
        code = str(r["referral_code_decoded"] or "")[:18]
        md.append(
            f"| {idx} | {addr} | `{r['risk_flag']}` | `{code}` | {int(r['active_days'])} | "
            f"{int(r['affiliate_unique_traders']) if pd.notna(r['affiliate_unique_traders']) else 0} | "
            f"${r['volume_usd']/1e6:,.2f}M | ${r['total_payout_usd']/1e3:,.2f}K |"
        )

    md += ["", "![Risk Signal Audit](figures/fig04_anti_sybil_leakage.png)"]
    (REPORT_DIR / "ANTI_SYBIL_LEAKAGE_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    metrics = {
        "total_payout_usd": round(tot_payout, 2),
        "same_addr_self_ref_n": self_n,
        "same_addr_self_ref_payout_usd": round(self_payout, 2),
        "same_addr_self_ref_rebate_only_usd": round(self_rebate_only, 2),
        "all_flagged_n": flagged_n,
        "all_flagged_payout_usd": round(flagged_payout, 2),
        "all_flagged_payout_share": round(flagged_payout / tot_payout, 4) if tot_payout > 0 else 0.0,
    }
    print("[SYBIL_AUDIT]", json.dumps(metrics))
    return metrics


if __name__ == "__main__":
    run()
