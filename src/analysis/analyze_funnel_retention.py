"""
Module 2: Acquisition Funnel, Cohort Retention (Wilson 95% CI) & Trader Lifecycle Segmentation.
- Funnel: Referral Code Bound -> First Trade -> D7 Repeat -> D30 Retention
- Strictly calibrated denominators (D7 excludes binds after 2026-11-23; D30 excludes after 2026-10-31)
- Compares organic partner codes vs. self-bound codes vs. GMX official direct discount codes
- 5-stage Trader Lifecycle (NEW / GROWING / MATURE_CORE / DORMANT_AT_RISK / CHURNED) as of 2026-11-30
"""

from __future__ import annotations

import json
import math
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


def wilson_ci(k: int, n: int, z: float = 1.959964) -> tuple[float, float, float]:
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return p, max(0.0, center - half), min(1.0, center + half)


def run() -> dict:
    con = duckdb.connect(str(DB_PATH), read_only=True)

    df_f = con.execute("SELECT * FROM ads_acquisition_funnel").df()
    df_lc = con.execute("""
        SELECT
            lifecycle_stage,
            COUNT(*) AS trader_count,
            SUM(total_volume_usd) AS volume_usd,
            SUM(vol_last_30d_usd) AS vol_30d_usd,
            SUM(total_discounts_usd + total_affiliate_rewards_usd) AS total_payout_usd,
            MEDIAN(active_days) AS median_active_days,
            MEDIAN(total_volume_usd) AS median_volume_usd
        FROM ads_trader_lifecycle
        GROUP BY 1
        ORDER BY volume_usd DESC
    """).df()

    df_monthly_f = con.execute("""
        SELECT
            CAST(bind_month_utc AS VARCHAR) AS bind_month,
            COUNT(*) AS bound_traders,
            SUM(converted_to_trade) AS converted_traders,
            AVG(converted_to_trade) AS conv_rate,
            COUNT(retained_d7) AS d7_eligible,
            SUM(COALESCE(retained_d7, 0)) AS d7_retained,
            COUNT(retained_d30) AS d30_eligible,
            SUM(COALESCE(retained_d30, 0)) AS d30_retained,
            SUM(total_volume_usd) AS cohort_volume_usd
        FROM ads_acquisition_funnel
        GROUP BY 1
        ORDER BY 1
    """).df()

    con.close()

    # Overall funnel (using binds <= 2026-10-31 for fair >=30d conversion window, plus full 6M)
    n_bound_all = len(df_f)
    n_conv_all = int(df_f["converted_to_trade"].sum())
    p_conv, ci_conv_lo, ci_conv_hi = wilson_ci(n_conv_all, n_bound_all)

    d7_mask = df_f["retained_d7"].notna()
    n_d7_elig = int(d7_mask.sum())
    n_d7_ret = int(df_f.loc[d7_mask, "retained_d7"].sum())
    p_d7, ci_d7_lo, ci_d7_hi = wilson_ci(n_d7_ret, n_d7_elig)

    d30_mask = df_f["retained_d30"].notna()
    n_d30_elig = int(d30_mask.sum())
    n_d30_ret = int(df_f.loc[d30_mask, "retained_d30"].sum())
    p_d30, ci_d30_lo, ci_d30_hi = wilson_ci(n_d30_ret, n_d30_elig)

    # Channel source comparison: Official GMX Direct Discount vs External Affiliate vs Self-Bound
    def classify_source(row):
        code = str(row["referral_code_decoded"] or "").upper()
        if row["is_self_bound"]:
            return "Self-Bound Referral"
        if "DIRECT_GMX" in code or "GMX" == code:
            return "Official GMX Direct Code"
        return "External Affiliate / KOL"

    df_f["source_type"] = df_f.apply(classify_source, axis=1)
    df_src = df_f.groupby("source_type").agg(
        bound=("trader", "count"),
        converted=("converted_to_trade", "sum"),
        d7_elig=("retained_d7", lambda s: s.notna().sum()),
        d7_ret=("retained_d7", lambda s: s.fillna(0).sum()),
        d30_elig=("retained_d30", lambda s: s.notna().sum()),
        d30_ret=("retained_d30", lambda s: s.fillna(0).sum()),
        volume_usd=("total_volume_usd", "sum"),
    ).reset_index()
    df_src["conv_rate"] = df_src["converted"] / df_src["bound"]
    df_src["d7_rate"] = df_src["d7_ret"] / df_src["d7_elig"].replace(0, np.nan)
    df_src["d30_rate"] = df_src["d30_ret"] / df_src["d30_elig"].replace(0, np.nan)

    # Chart 2: 2x2 Funnel & Lifecycle Dashboard
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    fig.suptitle("GMX v2 Arbitrum — Acquisition Funnel, Retention & Trader Lifecycle (2026-06 to 2026-11)", fontsize=13, fontweight="bold")

    # Panel 1: Overall Funnel Step Conversion
    ax = axes[0, 0]
    stages = ["1. Code Bound\n(100%)", f"2. First Trade\n({p_conv*100:.1f}%)", f"3. D7 Repeat*\n({p_d7*100:.1f}% of conv)", f"4. D30 Retained*\n({p_d30*100:.1f}% of conv)"]
    vals = [100.0, p_conv * 100, p_conv * p_d7 * 100, p_conv * p_d30 * 100]
    bars = ax.barh(stages[::-1], vals[::-1], color=["#8b5cf6", "#06b6d4", "#3b82f6", "#1e3a8a"], alpha=0.88)
    ax.set_xlabel("Share of Bound Cohort (%)")
    ax.set_title("End-to-End Referral Acquisition Funnel")
    for b in bars:
        w = b.get_width()
        ax.text(w + 1, b.get_y() + b.get_height() / 2, f"{w:.1f}%", va="center", fontsize=9, fontweight="bold")
    ax.set_xlim(0, 115)

    # Panel 2: Monthly Cohort Conversion & D7/D30 Retention
    ax = axes[0, 1]
    ms = [m[:7] for m in df_monthly_f["bind_month"]]
    x = np.arange(len(ms))
    ax.plot(x, df_monthly_f["conv_rate"] * 100, marker="o", linewidth=2, color="#2563eb", label="Bind -> Trade Conv %")
    d7_r = (df_monthly_f["d7_retained"] / df_monthly_f["d7_eligible"].replace(0, np.nan)) * 100
    d30_r = (df_monthly_f["d30_retained"] / df_monthly_f["d30_eligible"].replace(0, np.nan)) * 100
    ax.plot(x, d7_r, marker="s", linewidth=2, color="#16a34a", label="D7 Repeat % (of Converted)")
    ax.plot(x, d30_r, marker="^", linewidth=2, color="#ea580c", label="D30 Retained % (of Converted)")
    ax.set_xticks(x)
    ax.set_xticklabels(ms, fontsize=9)
    ax.set_ylabel("Rate (%)")
    ax.set_title("Monthly Acquisition Cohort Conversion & Retention")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 3: Source Type Comparison (Conversion & D30)
    ax = axes[1, 0]
    sx = np.arange(len(df_src))
    w = 0.28
    ax.bar(sx - w, df_src["conv_rate"] * 100, width=w, color="#2563eb", label="Bind -> Trade %")
    ax.bar(sx, df_src["d7_rate"].fillna(0) * 100, width=w, color="#16a34a", label="D7 Repeat %")
    ax.bar(sx + w, df_src["d30_rate"].fillna(0) * 100, width=w, color="#f59e0b", label="D30 Retained %")
    ax.set_xticks(sx)
    ax.set_xticklabels(df_src["source_type"], fontsize=8.5)
    ax.set_ylabel("Rate (%)")
    ax.set_title("Funnel Quality by Acquisition Source")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    # Panel 4: Trader Lifecycle Segmentation (Count vs Volume Share)
    ax = axes[1, 1]
    stage_order = ["MATURE_CORE", "GROWING", "NEW", "DORMANT_AT_RISK", "CHURNED"]
    lc_plot = df_lc.set_index("lifecycle_stage").reindex(stage_order).dropna().reset_index()
    tot_traders = lc_plot["trader_count"].sum()
    tot_vol = lc_plot["volume_usd"].sum()
    lx = np.arange(len(lc_plot))
    ax.bar(lx - 0.18, lc_plot["trader_count"] / tot_traders * 100, width=0.35, color="#64748b", label="% of Traders")
    ax.bar(lx + 0.18, lc_plot["volume_usd"] / tot_vol * 100, width=0.35, color="#0ea5e9", label="% of 6M Volume")
    ax.set_xticks(lx)
    ax.set_xticklabels(lc_plot["lifecycle_stage"], fontsize=8, rotation=12)
    ax.set_ylabel("Share (%)")
    ax.set_title("Trader Lifecycle Distribution (as of 2026-11-30)")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(FIG_DIR / "fig02_funnel_lifecycle.png", dpi=180)
    plt.close(fig)

    # Write Markdown Report
    md = [
        "# Acquisition Funnel, Retention & Lifecycle Report (`FUNNEL_LIFECYCLE_REPORT.md`)",
        "",
        "> **Scope**: 100% census of GMX v2 Arbitrum first-time referral bindings (`2026-06-01` to `2026-11-30`) matched against real referral trade activity. Denominators for D7 (`first_trade <= 2026-11-23`) and D30 (`first_trade <= 2026-10-31`) are strictly right-censoring calibrated.",
        "",
        "## 1. End-to-End Referral Acquisition Funnel",
        "",
        "| Funnel Step | Numerator / Denominator | Rate | Wilson 95% CI |",
        "| --- | ---: | ---: | --- |",
        f"| 1. Referral Code Bound (Top of Funnel) | `{n_bound_all:,}` | `100.00%` | — |",
        f"| 2. Bound → First Referred Trade | `{n_conv_all:,} / {n_bound_all:,}` | **`{p_conv*100:.2f}%`** | `[{ci_conv_lo*100:.2f}%, {ci_conv_hi*100:.2f}%]` |",
        f"| 3. D7 Rolling Repeat (of Converted, Calibrated) | `{n_d7_ret:,} / {n_d7_elig:,}` | **`{p_d7*100:.2f}%`** | `[{ci_d7_lo*100:.2f}%, {ci_d7_hi*100:.2f}%]` |",
        f"| 4. D30 Retention (Days 8–30, Calibrated) | `{n_d30_ret:,} / {n_d30_elig:,}` | **`{p_d30*100:.2f}%`** | `[{ci_d30_lo*100:.2f}%, {ci_d30_hi*100:.2f}%]` |",
        "",
        "## 2. Funnel Quality by Acquisition Source",
        "",
        "| Acquisition Source | Bound Traders | Converted | Conv Rate | D7 Repeat | D30 Retained | 6M Volume ($M) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, r in df_src.iterrows():
        d7_s = f"{r['d7_rate']*100:.1f}%" if pd.notna(r["d7_rate"]) else "N/A"
        d30_s = f"{r['d30_rate']*100:.1f}%" if pd.notna(r["d30_rate"]) else "N/A"
        md.append(
            f"| {r['source_type']} | {int(r['bound']):,} | {int(r['converted']):,} | "
            f"{r['conv_rate']*100:.2f}% | {d7_s} | {d30_s} | ${r['volume_usd']/1e6:,.2f}M |"
        )

    md += [
        "",
        "## 3. Trader Lifecycle Segmentation & Operational Playbook (as of `2026-11-30`)",
        "",
        "| Lifecycle Stage | Traders | Trader Share | 6M Volume ($M) | Volume Share | Median Active Days | Recommended Ops Action |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    playbooks = {
        "MATURE_CORE": "VIP fee-tier protection, dedicated BD support, early access to new perp markets",
        "GROWING": "Milestone volume rebate quest to graduate into MATURE_CORE",
        "NEW": "7-day onboarding nudge & first-trade fee discount reminder",
        "DORMANT_AT_RISK": "Win-back trigger (15–45d inactivity): targeted fee-rebate voucher before full churn",
        "CHURNED": "Low-cost automated reactivation on major market volatility events",
    }
    for _, r in lc_plot.iterrows():
        st = r["lifecycle_stage"]
        md.append(
            f"| `{st}` | {int(r['trader_count']):,} | {r['trader_count']/tot_traders*100:.1f}% | "
            f"${r['volume_usd']/1e6:,.2f}M | {r['volume_usd']/tot_vol*100:.1f}% | "
            f"{r['median_active_days']:.0f}d | {playbooks.get(st, '')} |"
        )

    md += [
        "",
        "![Funnel & Lifecycle](figures/fig02_funnel_lifecycle.png)",
    ]
    (REPORT_DIR / "FUNNEL_LIFECYCLE_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    metrics = {
        "bound_traders": n_bound_all,
        "converted_traders": n_conv_all,
        "bind_to_trade_conv": round(p_conv, 4),
        "d7_repeat_rate": round(p_d7, 4),
        "d30_retention_rate": round(p_d30, 4),
        "active_referred_traders_6m": int(tot_traders),
        "mature_core_volume_share": round(float(lc_plot.loc[lc_plot["lifecycle_stage"] == "MATURE_CORE", "volume_usd"].sum() / tot_vol), 4),
    }
    print("[FUNNEL]", json.dumps(metrics))
    return metrics


if __name__ == "__main__":
    run()
