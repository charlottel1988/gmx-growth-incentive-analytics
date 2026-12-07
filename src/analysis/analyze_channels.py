"""
Module 1: Affiliate & Referral Channel Performance Analytics.
Analyzes 6-month complete census of GMX v2 Arbitrum affiliate channels:
- Active/effective affiliates, channel tiering, volume & rebate concentration
- Rebate cost (bps), trader discount cost, total channel cost
- Clean organic channels vs. self-referral-dominated channels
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

    df_ch = con.execute("SELECT * FROM ads_channel_performance").df()
    df_monthly = con.execute("""
        SELECT
            CAST(month_utc AS VARCHAR) AS month_utc,
            COUNT(DISTINCT affiliate) AS active_affiliates,
            COUNT(DISTINCT CASE WHEN volume_usd >= 100000 THEN affiliate END) AS effective_affiliates_100k,
            SUM(trades_count) AS trades_count,
            SUM(volume_usd) AS volume_usd,
            SUM(rebates_usd) AS rebates_usd
        FROM (
            SELECT
                month_utc,
                affiliate,
                SUM(trades_count) AS trades_count,
                SUM(volume_usd) AS volume_usd,
                SUM(rebates_usd) AS rebates_usd
            FROM dwd_affiliate_hourly
            GROUP BY 1, 2
        )
        GROUP BY 1
        ORDER BY 1
    """).df()

    df_seg = con.execute("""
        SELECT
            channel_segment,
            COUNT(*) AS affiliate_count,
            SUM(active_referred_traders) AS referred_traders,
            SUM(total_volume_usd) AS volume_usd,
            SUM(total_rebates_usd) AS rebates_usd,
            SUM(trader_discounts_usd) AS discounts_usd,
            SUM(total_channel_cost_usd) AS total_cost_usd,
            SUM(self_ref_volume_usd) AS self_ref_volume_usd
        FROM ads_channel_performance
        GROUP BY 1
        ORDER BY volume_usd DESC
    """).df()

    df_tier = con.execute("""
        SELECT
            tier_label,
            COUNT(*) AS affiliate_count,
            SUM(total_volume_usd) AS volume_usd,
            SUM(total_rebates_usd) AS rebates_usd,
            SUM(total_rebates_usd) / NULLIF(SUM(total_volume_usd), 0) * 10000.0 AS avg_rebate_bps
        FROM ads_channel_performance
        GROUP BY 1
        ORDER BY volume_usd DESC
    """).df()

    con.close()

    total_aff = len(df_ch)
    eff_aff = int((df_ch["total_volume_usd"] >= 100_000).sum())
    total_vol = float(df_ch["total_volume_usd"].sum())
    total_reb = float(df_ch["total_rebates_usd"].sum())
    total_disc = float(df_ch["trader_discounts_usd"].sum())
    total_cost = total_reb + total_disc
    avg_reb_bps = (total_reb / total_vol * 10000.0) if total_vol > 0 else 0.0
    avg_cost_bps = (total_cost / total_vol * 10000.0) if total_vol > 0 else 0.0

    top10_vol_share = float(df_ch.head(10)["total_volume_usd"].sum() / total_vol) if total_vol > 0 else 0.0
    top20_vol_share = float(df_ch.head(20)["total_volume_usd"].sum() / total_vol) if total_vol > 0 else 0.0
    top1_pct_n = max(1, int(round(total_aff * 0.01)))
    top1_pct_vol_share = float(df_ch.head(top1_pct_n)["total_volume_usd"].sum() / total_vol) if total_vol > 0 else 0.0

    # Chart 1: 2x2 Channel Performance Dashboard
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    fig.suptitle("GMX v2 Arbitrum — Affiliate Channel Performance (2026-06 to 2026-11, Real On-Chain Census)", fontsize=13, fontweight="bold")

    # Panel 1: Monthly Volume & Active Affiliates
    ax = axes[0, 0]
    months = [m[:7] for m in df_monthly["month_utc"]]
    x = np.arange(len(months))
    bars = ax.bar(x, df_monthly["volume_usd"] / 1e9, color="#2563eb", alpha=0.85, label="Referral Volume ($B)")
    ax.set_xticks(x)
    ax.set_xticklabels(months, fontsize=9)
    ax.set_ylabel("Referral Volume ($ Billion)", color="#2563eb")
    ax.set_title("Monthly Referred Volume & Active Affiliates")
    ax2 = ax.twinx()
    ax2.plot(x, df_monthly["active_affiliates"], color="#ea580c", marker="o", linewidth=2, label="Active Affiliates")
    ax2.set_ylabel("Active Affiliates", color="#ea580c")
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h, f"${h:.2f}B", ha="center", va="bottom", fontsize=8)

    # Panel 2: Channel Segment Volume Share
    ax = axes[0, 1]
    seg_sorted = df_seg.sort_values("volume_usd", ascending=True)
    colors = ["#ef4444" if s == "SELF_REFERRAL_ONLY" else "#0ea5e9" for s in seg_sorted["channel_segment"]]
    ax.barh(seg_sorted["channel_segment"], seg_sorted["volume_usd"] / 1e9, color=colors, alpha=0.88)
    ax.set_xlabel("6-Month Volume ($ Billion)")
    ax.set_title("Volume by Channel Segment")
    for i, (_, r) in enumerate(seg_sorted.iterrows()):
        share = r["volume_usd"] / total_vol * 100
        ax.text(r["volume_usd"] / 1e9, i, f" ${r['volume_usd']/1e9:.2f}B ({share:.1f}%, n={int(r['affiliate_count'])})", va="center", fontsize=8)

    # Panel 3: Lorenz / Cumulative Concentration Curve
    ax = axes[1, 0]
    cum_vol = np.cumsum(df_ch["total_volume_usd"].values) / total_vol * 100
    cum_aff = np.arange(1, len(df_ch) + 1) / len(df_ch) * 100
    ax.plot(cum_aff, cum_vol, color="#16a34a", linewidth=2.2, label="Actual Concentration")
    ax.plot([0, 100], [0, 100], linestyle="--", color="gray", alpha=0.6, label="Equality Line")
    ax.axvline(1, color="#dc2626", linestyle=":", alpha=0.8)
    ax.annotate(f"Top 1% ({top1_pct_n} affiliates)\n= {top1_pct_vol_share*100:.1f}% Volume", xy=(1, top1_pct_vol_share * 100), xytext=(15, 70),
                arrowprops=dict(arrowstyle="->", color="#dc2626"), fontsize=9, fontweight="bold")
    ax.set_xlabel("Cumulative % of Affiliates (Ranked by Volume)")
    ax.set_ylabel("Cumulative % of Referred Volume")
    ax.set_title("Affiliate Volume Concentration (Pareto Curve)")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 4: Effective Rebate Rate (bps) by GMX Affiliate Tier
    ax = axes[1, 1]
    ax.bar(df_tier["tier_label"], df_tier["avg_rebate_bps"], color=["#6366f1", "#14b8a6", "#f59e0b"][:len(df_tier)], alpha=0.88)
    ax.set_ylabel("Realized Affiliate Rebate Rate (bps)")
    ax.set_title("Realized Rebate Rate by Affiliate Tier")
    for i, (_, r) in enumerate(df_tier.iterrows()):
        ax.text(i, r["avg_rebate_bps"], f"{r['avg_rebate_bps']:.2f} bps\n(n={int(r['affiliate_count'])})", ha="center", va="bottom", fontsize=8)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(FIG_DIR / "fig01_channel_quality.png", dpi=180)
    plt.close(fig)

    # Write Markdown Report
    md = [
        "# Channel & Affiliate Performance Report (`CHANNEL_PERFORMANCE_REPORT.md`)",
        "",
        "> **Data Scope**: 100% census of GMX v2 Arbitrum referral trades over 6 complete UTC months (`2026-06-01` to `2026-11-30`). Zero synthetic data.",
        "",
        "## 1. Executive KPIs",
        "",
        "| KPI | Value | Business Interpretation |",
        "| --- | ---: | --- |",
        f"| Active Affiliates (6M) | `{total_aff:,}` | Unique affiliate addresses generating ≥1 referred trade |",
        f"| Effective Affiliates (≥$100K Vol) | `{eff_aff:,}` (`{eff_aff/total_aff*100:.1f}%`) | Channels exceeding minimum commercial scale |",
        f"| Total Referred Volume | `${total_vol/1e9:.2f}B` | 6-month referred trading volume on GMX v2 Arbitrum |",
        f"| Total Affiliate Rebates Paid | `${total_reb:,.2f}` (`{avg_reb_bps:.2f} bps`) | Direct commission paid to channel partners |",
        f"| Total Trader Discounts Paid | `${total_disc:,.2f}` | Fee discount passed through to referred traders |",
        f"| Total Channel Cost (Rebate + Discount) | `${total_cost:,.2f}` (`{avg_cost_bps:.2f} bps`) | Combined referral acquisition & retention subsidy |",
        f"| Top 1% Affiliate Volume Share | `{top1_pct_vol_share*100:.2f}%` (`{top1_pct_n}` affiliates) | Extreme Pareto concentration (Top 10 = `{top10_vol_share*100:.1f}%`, Top 20 = `{top20_vol_share*100:.1f}%`) |",
        "",
        "## 2. Channel Segmentation Breakdown",
        "",
        "| Channel Segment | Affiliates | Active Referred Traders | 6M Volume ($M) | Volume Share | Rebates ($K) | Total Cost ($K) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, r in df_seg.iterrows():
        md.append(
            f"| `{r['channel_segment']}` | {int(r['affiliate_count']):,} | {int(r['referred_traders']):,} | "
            f"${r['volume_usd']/1e6:,.2f}M | {r['volume_usd']/total_vol*100:.1f}% | "
            f"${r['rebates_usd']/1e3:,.1f}K | ${r['total_cost_usd']/1e3:,.1f}K |"
        )

    md += [
        "",
        "## 3. Monthly Trend (2026-06 to 2026-11)",
        "",
        "| Month | Active Affiliates | Effective Affiliates (≥$100K) | Trades | Referred Volume ($M) | Rebates ($K) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, r in df_monthly.iterrows():
        md.append(
            f"| {r['month_utc'][:7]} | {int(r['active_affiliates']):,} | {int(r['effective_affiliates_100k']):,} | "
            f"{int(r['trades_count']):,} | ${r['volume_usd']/1e6:,.2f}M | ${r['rebates_usd']/1e3:,.1f}K |"
        )

    md += [
        "",
        "## 4. Top 10 Channels (Anonymized Address Prefix)",
        "",
        "| Rank | Affiliate | Tier | Segment | Active Traders | 6M Volume ($M) | Rebates ($K) | Rebate (bps) | Self-Ref Share |",
        "| ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for idx, (_, r) in enumerate(df_ch.head(10).iterrows(), 1):
        addr = f"`{r['affiliate'][:6]}...{r['affiliate'][-4:]}`"
        md.append(
            f"| {idx} | {addr} | {r['tier_label']} | `{r['channel_segment']}` | "
            f"{int(r['active_referred_traders']):,} | ${r['total_volume_usd']/1e6:,.2f}M | "
            f"${r['total_rebates_usd']/1e3:,.1f}K | {r['rebate_rate_bps']:.2f} | {r['self_ref_volume_share']*100:.1f}% |"
        )

    md += [
        "",
        "> **Attribution Boundary Note**: On-chain `affiliateReferralTradeStatsByHours` records exact historical affiliate volume & rebates (`$8,995.16M` / `$244,970.20`, reconciling to `$0.00` with `traderReferralTradeStatsByHours`), whereas `traderReferrals` only exposes each trader's **latest** bound affiliate. Consequently, `165` affiliates (`4.8%` of volume, including Rank #5) show `0` *current* mapped traders because their historical traders later switched to another code (often GMX official discount codes). Similarly, `SELF_REFERRAL_ONLY` (`46` affiliates) counts affiliates whose sole mapped trader is themselves; an additional `13` self-referring addresses also referred external traders (total `59` exact self-referrals in `ANTI_SYBIL_LEAKAGE_REPORT.md`).",
        "",
        "![Channel Quality](figures/fig01_channel_quality.png)",
    ]
    (REPORT_DIR / "CHANNEL_PERFORMANCE_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    metrics = {
        "active_affiliates": total_aff,
        "effective_affiliates_100k": eff_aff,
        "total_referred_volume_usd": round(total_vol, 2),
        "total_rebates_usd": round(total_reb, 2),
        "total_discounts_usd": round(total_disc, 2),
        "total_channel_cost_usd": round(total_cost, 2),
        "avg_rebate_bps": round(avg_reb_bps, 3),
        "top1_pct_volume_share": round(top1_pct_vol_share, 4),
        "top10_volume_share": round(top10_vol_share, 4),
    }
    print("[CHANNEL]", json.dumps(metrics))
    return metrics


if __name__ == "__main__":
    run()
