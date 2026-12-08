"""
Module 2 (Audit-Hardened): Acquisition Funnel, Exact vs. Interval Retention & Lifecycle.
- Uses bind timestamp (`bind_ts`) vs hourly trade buckets; explicitly flags `same_hour_ambiguous`
  trades and reports Strict (> bind hour) vs Inclusive (>= bind hour) sensitivity.
- Reports fixed-window bind-to-trade conversion (D7 / D30, right-censoring calibrated).
- Separates New-to-Window Addresses vs Existing Traders Binding a New Code (`had_pre_bind_trades`).
- Reports BOTH Exact Day (+7 / +30) Retention and Interval Repeat Rates (D1–7 / D8–30)
  with explicit valid denominators and Wilson 95% CIs.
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
            MEDIAN(active_days) AS median_active_days
        FROM ads_trader_lifecycle
        GROUP BY 1
        ORDER BY volume_usd DESC
    """).df()
    con.close()

    n_bound = len(df_f)
    n_pre_bind = int(df_f["had_pre_bind_trades"].sum())
    n_ambig = int(df_f["has_same_hour_ambiguous_trade"].sum())

    # Strictly new-to-window binds (no pre-bind trades in window)
    df_new = df_f[~df_f["had_pre_bind_trades"]].copy()

    # Source summary (all unique binds + strict-vs-inclusive sensitivity + fixed D7/D30 bind conv)
    def summarize_group(g: pd.DataFrame) -> dict:
        nb = len(g)
        nc_incl = int(g["converted_to_trade"].sum())
        nc_strict = int(g["converted_strict_post_hour"].sum())
        n_amb = int(g["has_same_hour_ambiguous_trade"].sum())

        d7b_m = g["converted_within_d7_of_bind"].notna()
        d30b_m = g["converted_within_d30_of_bind"].notna()
        d7b_k, d7b_n = int(g.loc[d7b_m, "converted_within_d7_of_bind"].sum()), int(d7b_m.sum())
        d30b_k, d30b_n = int(g.loc[d30b_m, "converted_within_d30_of_bind"].sum()), int(d30b_m.sum())

        ed7_m = g["exact_d7_retained"].notna()
        ed30_m = g["exact_d30_retained"].notna()
        rd7_m = g["retained_d7"].notna()
        rd30_m = g["retained_d30"].notna()

        return {
            "bound": nb,
            "new_only": int((~g["had_pre_bind_trades"]).sum()),
            "pre_bind_existing": int(g["had_pre_bind_trades"].sum()),
            "ambig_same_hour": n_amb,
            "conv_incl": nc_incl,
            "conv_strict": nc_strict,
            "d7_bind_k": d7b_k, "d7_bind_n": d7b_n,
            "d30_bind_k": d30b_k, "d30_bind_n": d30b_n,
            "exact_d7_k": int(g.loc[ed7_m, "exact_d7_retained"].sum()), "exact_d7_n": int(ed7_m.sum()),
            "exact_d30_k": int(g.loc[ed30_m, "exact_d30_retained"].sum()), "exact_d30_n": int(ed30_m.sum()),
            "roll_d7_k": int(g.loc[rd7_m, "retained_d7"].sum()), "roll_d7_n": int(rd7_m.sum()),
            "roll_d30_k": int(g.loc[rd30_m, "retained_d30"].sum()), "roll_d30_n": int(rd30_m.sum()),
            "vol_incl_usd": float(g["total_volume_usd"].sum()),
            "vol_strict_usd": float(g["strict_post_bind_volume_usd"].sum()),
        }

    overall = summarize_group(df_f)
    new_only_overall = summarize_group(df_new)
    src_rows = []
    for src, grp in df_f.groupby("acquisition_source"):
        s = summarize_group(grp)
        s["source"] = src
        src_rows.append(s)
    df_src = pd.DataFrame(src_rows).sort_values("bound", ascending=False)

    # Also compute External Affiliate / KOL strictly on new-to-window addresses
    ext_new = summarize_group(df_new[df_new["acquisition_source"] == "External Affiliate / KOL"])

    # Chart 2: Funnel, Sensitivity & Lifecycle
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    fig.suptitle("GMX v2 Arbitrum — Timestamp-Calibrated Acquisition Funnel & Lifecycle (2026-06 to 2026-11)", fontsize=13, fontweight="bold")

    # Panel 1: External Affiliate / KOL Conversion Sensitivity (Inclusive vs Strict vs D7/D30 Fixed Bind)
    ax = axes[0, 0]
    ext_row = df_src[df_src["source"] == "External Affiliate / KOL"].iloc[0]
    labels = ["Inclusive\n(>=Bind Hr)", "Strict\n(>Bind Hr)", "Fixed D7\nfrom Bind", "Fixed D30\nfrom Bind", "New-Addr Only\n(Strict)"]
    vals = [
        ext_row["conv_incl"] / ext_row["bound"] * 100,
        ext_row["conv_strict"] / ext_row["bound"] * 100,
        ext_row["d7_bind_k"] / max(1, ext_row["d7_bind_n"]) * 100,
        ext_row["d30_bind_k"] / max(1, ext_row["d30_bind_n"]) * 100,
        ext_new["conv_strict"] / max(1, ext_new["bound"]) * 100,
    ]
    bars = ax.bar(labels, vals, color=["#2563eb", "#0ea5e9", "#16a34a", "#10b981", "#6366f1"], alpha=0.88)
    ax.set_ylabel("Bind → Trade Conversion (%)")
    ax.set_title("External Affiliate / KOL Conversion Sensitivity")
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_ylim(0, 105)
    ax.grid(axis="y", alpha=0.25)

    # Panel 2: Exact Day Retention vs Rolling Interval Repeat (All Converted)
    ax = axes[0, 1]
    r_labels = ["Exact Day +7\nRetention", "Rolling D1–D7\nRepeat", "Exact Day +30\nRetention", "Rolling D8–D30\nRepeat"]
    r_vals = [
        overall["exact_d7_k"] / max(1, overall["exact_d7_n"]) * 100,
        overall["roll_d7_k"] / max(1, overall["roll_d7_n"]) * 100,
        overall["exact_d30_k"] / max(1, overall["exact_d30_n"]) * 100,
        overall["roll_d30_k"] / max(1, overall["roll_d30_n"]) * 100,
    ]
    bars = ax.bar(r_labels, r_vals, color=["#f59e0b", "#16a34a", "#ea580c", "#2563eb"], alpha=0.88)
    ax.set_ylabel("Rate (% of Calibrated Converted Cohort)")
    ax.set_title("Exact Day Retention vs. Interval Repeat Rate")
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h, f"{h:.1f}%", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax.set_ylim(0, 80)
    ax.grid(axis="y", alpha=0.25)

    # Panel 3: Acquisition Source Conversion & D30 Repeat
    ax = axes[1, 0]
    sx = np.arange(len(df_src))
    w = 0.28
    ax.bar(sx - w, df_src["conv_incl"] / df_src["bound"] * 100, width=w, color="#2563eb", label="Conv (Incl. Same Hr)")
    ax.bar(sx, df_src["conv_strict"] / df_src["bound"] * 100, width=w, color="#0ea5e9", label="Conv (Strict >Bind Hr)")
    ax.bar(sx + w, df_src["roll_d30_k"] / df_src["roll_d30_n"].replace(0, np.nan).fillna(1) * 100, width=w, color="#f59e0b", label="D8–D30 Repeat %")
    ax.set_xticks(sx)
    ax.set_xticklabels(df_src["source"], fontsize=8, rotation=10)
    ax.set_ylabel("Rate (%)")
    ax.set_title("Funnel Metrics by Acquisition Source (incl. UNKNOWN)")
    ax.legend(fontsize=7.5)
    ax.grid(axis="y", alpha=0.25)

    # Panel 4: Lifecycle Segmentation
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

    # Write Audit-Hardened Markdown Report
    md = [
        "# Acquisition Funnel, Exact vs. Interval Retention & Lifecycle Report (`FUNNEL_LIFECYCLE_REPORT.md`)",
        "",
        "> **Audit-Hardened Scope (P0-3)**:",
        f"> - Deduplicated to `{n_bound:,}` unique bound addresses (`2026-06-01` to `2026-11-30`), separating `{n_bound - n_pre_bind:,}` new-to-window addresses from `{n_pre_bind:,}` existing traders who bound a new code after prior trades in the window.",
        f"> - Uses **binding timestamp (`bind_ts`)** against hourly trade buckets: `{n_ambig:,}` bound addresses traded inside the **same hourly bucket** as their bind (`AMBIGUOUS_SAME_HOUR`). Both **Inclusive (`>= bind hour`)** and **Strict (`> bind hour`)** bounds are reported below.",
        "> - Unverified / unmapped codes are explicitly classified as `UNKNOWN` rather than defaulted to External KOL.",
        "",
        "## 1. End-to-End Funnel & Exact vs. Interval Retention (Explicit Valid Denominators)",
        "",
        "| Metric | Numerator / Valid Denominator | Rate | Wilson 95% CI |",
        "| --- | ---: | ---: | --- |",
    ]
    def add_row(label, k, n):
        p, lo, hi = wilson_ci(k, n)
        md.append(f"| {label} | `{k:,} / {n:,}` | **`{p*100:.2f}%`** | `[{lo*100:.2f}%, {hi*100:.2f}%]` |")

    add_row("Bind → Trade (All Binds, Inclusive `>= bind hour`)", overall["conv_incl"], overall["bound"])
    add_row("Bind → Trade (All Binds, Strict `> bind hour`)", overall["conv_strict"], overall["bound"])
    add_row("Fixed D7 Bind-to-Trade Conversion (`bind <= 2026-11-23`)", overall["d7_bind_k"], overall["d7_bind_n"])
    add_row("Fixed D30 Bind-to-Trade Conversion (`bind <= 2026-10-31`)", overall["d30_bind_k"], overall["d30_bind_n"])
    add_row("Exact Day +7 Retention (of Converted, `first_trade <= 11-23`)", overall["exact_d7_k"], overall["exact_d7_n"])
    add_row("Rolling D1–D7 Repeat Rate (of Converted, `first_trade <= 11-23`)", overall["roll_d7_k"], overall["roll_d7_n"])
    add_row("Exact Day +30 Retention (of Converted, `first_trade <= 10-31`)", overall["exact_d30_k"], overall["exact_d30_n"])
    add_row("Rolling D8–D30 Repeat Rate (of Converted, `first_trade <= 10-31`)", overall["roll_d30_k"], overall["roll_d30_n"])

    md += [
        "",
        "## 2. Acquisition Source Breakdown & Same-Hour Ambiguity Sensitivity",
        "",
        "| Acquisition Source | Bound (New / Pre-Exist) | Ambig Same-Hr | Conv Incl. (`>=Hr`) | Conv Strict (`>Hr`) | Fixed D7 Bind Conv | Exact D7 / Roll D1–7 | Exact D30 / Roll D8–30 | Post-Bind Vol ($M) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, r in df_src.iterrows():
        c_in = r["conv_incl"] / r["bound"] * 100
        c_st = r["conv_strict"] / r["bound"] * 100
        d7b = r["d7_bind_k"] / max(1, r["d7_bind_n"]) * 100
        ed7 = r["exact_d7_k"] / max(1, r["exact_d7_n"]) * 100
        rd7 = r["roll_d7_k"] / max(1, r["roll_d7_n"]) * 100
        ed30 = r["exact_d30_k"] / max(1, r["exact_d30_n"]) * 100
        rd30 = r["roll_d30_k"] / max(1, r["roll_d30_n"]) * 100
        md.append(
            f"| `{r['source']}` | `{int(r['bound']):,}` (`{int(r['new_only']):,}` / `{int(r['pre_bind_existing']):,}`) | `{int(r['ambig_same_hour']):,}` | "
            f"**`{c_in:.2f}%`** | **`{c_st:.2f}%`** | `{d7b:.2f}%` | `{ed7:.1f}%` / `{rd7:.1f}%` | `{ed30:.1f}%` / `{rd30:.1f}%` | `${r['vol_incl_usd']/1e6:,.2f}M` |"
        )

    md += [
        "",
        f"> **Key Sensitivity Finding**: For `External Affiliate / KOL` (`n = {int(ext_row['bound']):,}`), inclusive bind-to-trade conversion is **`{ext_row['conv_incl']/ext_row['bound']*100:.2f}%`** (`{int(ext_row['conv_incl']):,}/{int(ext_row['bound']):,}`), while **strict post-bind-hour conversion** (excluding traders who only traded inside the ambiguous binding hour) drops to **`{ext_row['conv_strict']/ext_row['bound']*100:.2f}%`** (`{int(ext_row['conv_strict']):,}/{int(ext_row['bound']):,}`). Restricting strictly to new-to-window addresses (`n = {ext_new['bound']:,}`) yields **`{ext_new['conv_strict']/max(1,ext_new['bound'])*100:.2f}%`** strict conversion.",
        "",
        "## 3. Trader Lifecycle Segmentation (as of `2026-11-30`)",
        "",
        "| Lifecycle Stage | Traders | Trader Share | 6M Volume ($M) | Volume Share | Median Active Days |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for _, r in lc_plot.iterrows():
        md.append(
            f"| `{r['lifecycle_stage']}` | {int(r['trader_count']):,} | {r['trader_count']/tot_traders*100:.1f}% | "
            f"${r['volume_usd']/1e6:,.2f}M | {r['volume_usd']/tot_vol*100:.1f}% | {r['median_active_days']:.0f}d |"
        )

    md += ["", "![Funnel & Lifecycle](figures/fig02_funnel_lifecycle.png)"]
    (REPORT_DIR / "FUNNEL_LIFECYCLE_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    metrics = {
        "bound_unique": n_bound,
        "pre_bind_existing": n_pre_bind,
        "ambiguous_same_hour": n_ambig,
        "ext_kol_conv_incl": round(ext_row["conv_incl"] / ext_row["bound"], 4),
        "ext_kol_conv_strict": round(ext_row["conv_strict"] / ext_row["bound"], 4),
        "exact_d7_retention": round(overall["exact_d7_k"] / max(1, overall["exact_d7_n"]), 4),
        "rolling_d1_d7_repeat": round(overall["roll_d7_k"] / max(1, overall["roll_d7_n"]), 4),
        "exact_d30_retention": round(overall["exact_d30_k"] / max(1, overall["exact_d30_n"]), 4),
        "rolling_d8_d30_repeat": round(overall["roll_d30_k"] / max(1, overall["roll_d30_n"]), 4),
    }
    print("[FUNNEL_AUDIT]", json.dumps(metrics))
    return metrics


if __name__ == "__main__":
    run()
