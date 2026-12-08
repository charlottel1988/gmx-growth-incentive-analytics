"""
Module 3 (Audit-Hardened): Natural-Experiment Difference-in-Differences (DiD)
Evaluation of Arbitrum STIP & LTIPP Incentives on GMX v2.

Methodological Controls (P0-4 & P0-5):
- Date-paired cross-chain difference series: delta_y_t = log1p(Y_arb,t) - log1p(Y_avax,t)
  (and level difference delta_Y_t = Y_arb,t - Y_avax,t), eliminating shared daily crypto shocks.
- Newey-West (Bartlett) HAC SEs on the paired time series with 7 / 14 / 28-day lag sensitivity.
- Event-study monthly dynamic treatment effects, pre-trend 95% CI, in-time placebo test
  (2023-09-25), and pre-period baseline sensitivity (2023-08-01 / 08-15 / 09-01).
- Explicit 95% uncertainty intervals for incremental USD estimates.
- Budget-cost valuation scenarios (8M / 10M / 12M ARB at real avg Binance ARBUSDT price)
  distinguishing Gross Fee Recovery Ratio vs. Protocol+Staker Fee Share (37%) Recovery Ratio.
- Honest scope limits: 1 treated chain vs. 1 control chain; p > 0.05 pre-trend does NOT
  prove causal identification; non-significant results preserved without tuning.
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

# GMX v2 public fee split: 63% GM Liquidity Providers, 27% GMX Stakers, 10% Protocol Treasury
PROTOCOL_AND_STAKER_FEE_SHARE = 0.37


def ols_newey_west_hac(y: np.ndarray, X: np.ndarray, maxlags: int = 14) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n, k = X.shape
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ (X.T @ y)
    e = y - X @ beta
    Xe = X * e[:, None]
    S = Xe.T @ Xe
    for lag in range(1, maxlags + 1):
        w = 1.0 - lag / (maxlags + 1.0)
        G = Xe[lag:].T @ Xe[:-lag]
        S += w * (G + G.T)
    cov = xtx_inv @ S @ xtx_inv * (n / max(1, n - k))
    se = np.sqrt(np.maximum(np.diag(cov), 1e-18))
    z = np.abs(beta / se)
    pvals = np.array([math.erfc(zi / math.sqrt(2.0)) for zi in z])
    return beta, se, pvals


def build_paired_panel(df: pd.DataFrame) -> pd.DataFrame:
    arb = df[df["chain"] == "arbitrum"].set_index("date_utc")
    avax = df[df["chain"] == "avalanche"].set_index("date_utc")
    common = arb.index.intersection(avax.index)
    p = pd.DataFrame(index=common).sort_index()
    p["incentive_regime"] = arb.loc[common, "incentive_regime"]
    p["arb_close_usd"] = arb.loc[common, "arb_close_usd"]
    for col in ["total_volume_usd", "total_fee_usd"]:
        p[f"arb_{col}"] = arb.loc[common, col].astype(float)
        p[f"avax_{col}"] = avax.loc[common, col].astype(float)
        p[f"diff_log_{col}"] = np.log1p(p[f"arb_{col}"].clip(lower=0)) - np.log1p(p[f"avax_{col}"].clip(lower=0))
        p[f"diff_lvl_{col}"] = p[f"arb_{col}"] - p[f"avax_{col}"]
    return p.reset_index()


def run_paired_did(
    paired: pd.DataFrame,
    outcome_col: str,
    treat_regime: str,
    pre_start: str = "2023-08-15",
    maxlags: int = 14,
) -> dict:
    pre_mask = (paired["date_utc"] >= pre_start) & (paired["date_utc"] <= "2023-11-07")
    post_mask = paired["incentive_regime"] == treat_regime
    sub = paired[pre_mask | post_mask].copy().sort_values("date_utc")
    sub["post"] = (sub["incentive_regime"] == treat_regime).astype(float)

    X = np.column_stack([np.ones(len(sub)), sub["post"].to_numpy()])
    # Log-diff DiD
    y_log = sub[f"diff_log_{outcome_col}"].to_numpy()
    b_log, se_log, p_log = ols_newey_west_hac(y_log, X, maxlags=maxlags)
    beta, se, pval = float(b_log[1]), float(se_log[1]), float(p_log[1])

    pct_lift = (math.exp(beta) - 1.0) * 100.0
    ci_lo = (math.exp(beta - 1.96 * se) - 1.0) * 100.0
    ci_hi = (math.exp(beta + 1.96 * se) - 1.0) * 100.0

    # Level-diff DiD (USD/day)
    y_lvl = sub[f"diff_lvl_{outcome_col}"].to_numpy()
    b_lvl, se_lvl, p_lvl = ols_newey_west_hac(y_lvl, X, maxlags=maxlags)

    # Incremental USD & 95% CI from log-diff specification
    actual_sum = float(sub.loc[sub["post"] == 1, f"arb_{outcome_col}"].sum())
    inc_point = actual_sum * (1.0 - math.exp(-beta))
    inc_ci_lo = actual_sum * (1.0 - math.exp(-(beta - 1.96 * se)))
    inc_ci_hi = actual_sum * (1.0 - math.exp(-(beta + 1.96 * se)))

    return {
        "regime": treat_regime,
        "outcome": outcome_col,
        "pre_start": pre_start,
        "maxlags": maxlags,
        "n_days": int(len(sub)),
        "beta_log": round(beta, 4),
        "se_hac": round(se, 4),
        "p_value": round(pval, 6),
        "pct_lift": round(pct_lift, 2),
        "ci95_lo_pct": round(ci_lo, 2),
        "ci95_hi_pct": round(ci_hi, 2),
        "level_did_usd_per_day": round(float(b_lvl[1]), 2),
        "level_se_usd_per_day": round(float(se_lvl[1]), 2),
        "level_p_value": round(float(p_lvl[1]), 6),
        "actual_usd": round(actual_sum, 2),
        "incremental_usd": round(inc_point, 2),
        "incremental_ci95_lo_usd": round(inc_ci_lo, 2),
        "incremental_ci95_hi_usd": round(inc_ci_hi, 2),
    }


def pretrend_and_placebo(paired: pd.DataFrame, outcome_col: str, pre_start: str = "2023-08-15", maxlags: int = 14) -> dict:
    pre = paired[(paired["date_utc"] >= pre_start) & (paired["date_utc"] <= "2023-11-07")].copy().sort_values("date_utc")
    t = np.arange(len(pre), dtype=float)
    y = pre[f"diff_log_{outcome_col}"].to_numpy()
    b, se, p = ols_newey_west_hac(y, np.column_stack([np.ones(len(pre)), t]), maxlags=maxlags)

    # In-time placebo test splitting pre-period at 2023-09-25
    placebo_post = (pre["date_utc"] >= "2023-09-25").astype(float).to_numpy()
    bp, sep, pp = ols_newey_west_hac(y, np.column_stack([np.ones(len(pre)), placebo_post]), maxlags=maxlags)
    return {
        "slope": round(float(b[1]), 5),
        "slope_se": round(float(se[1]), 5),
        "slope_ci95": [round(float(b[1] - 1.96 * se[1]), 5), round(float(b[1] + 1.96 * se[1]), 5)],
        "slope_pval": round(float(p[1]), 4),
        "placebo_beta": round(float(bp[1]), 4),
        "placebo_se": round(float(sep[1]), 4),
        "placebo_pval": round(float(pp[1]), 4),
    }


def monthly_event_study(paired: pd.DataFrame, outcome_col: str, maxlags: int = 7) -> pd.DataFrame:
    sub = paired[(paired["date_utc"] >= "2023-08-15") & (paired["date_utc"] <= "2024-12-31")].copy()
    # Relative 30-day bins anchored at STIP start (2023-11-08 -> bin 0; bin -1 is ref)
    sub["rel_month"] = np.floor((sub["date_utc"] - pd.Timestamp("2023-11-08")).dt.days / 30.0).astype(int)
    sub = sub[(sub["rel_month"] >= -3) & (sub["rel_month"] <= 12)].copy()
    bins = sorted([m for m in sub["rel_month"].unique() if m != -1])
    X_cols = [np.ones(len(sub))] + [(sub["rel_month"] == m).astype(float).to_numpy() for m in bins]
    X = np.column_stack(X_cols)
    y = sub[f"diff_log_{outcome_col}"].to_numpy()
    b, se, p = ols_newey_west_hac(y, X, maxlags=maxlags)
    rows = [{"rel_month": -1, "beta": 0.0, "se": 0.0, "pval": 1.0}]
    for i, m in enumerate(bins, 1):
        rows.append({"rel_month": int(m), "beta": float(b[i]), "se": float(se[i]), "pval": float(p[i])})
    return pd.DataFrame(rows).sort_values("rel_month").reset_index(drop=True)


def run() -> dict:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    df = con.execute("SELECT * FROM dwd_protocol_daily ORDER BY chain, date_utc").df()
    con.close()
    df["date_utc"] = pd.to_datetime(df["date_utc"])
    paired = build_paired_panel(df)
    paired_did = paired[(paired["date_utc"] >= "2023-08-01") & (paired["date_utc"] <= "2024-12-31")].copy()

    # Primary specification: paired diff series, pre_start=2023-08-15, Newey-West HAC maxlags=14
    regimes = ["STIP_ACTIVE", "POST_STIP_COOLDOWN", "LTIPP_STIP_BRIDGE", "POST_INCENTIVE_ORGANIC"]
    vol_res = [run_paired_did(paired_did, "total_volume_usd", r, pre_start="2023-08-15", maxlags=14) for r in regimes]
    fee_res = [run_paired_did(paired_did, "total_fee_usd", r, pre_start="2023-08-15", maxlags=14) for r in regimes]

    # Sensitivity 1: HAC lag sensitivity (7 / 14 / 28 days) on STIP_ACTIVE
    lag_sens_vol = [run_paired_did(paired_did, "total_volume_usd", "STIP_ACTIVE", pre_start="2023-08-15", maxlags=L) for L in [7, 14, 28]]
    lag_sens_fee = [run_paired_did(paired_did, "total_fee_usd", "STIP_ACTIVE", pre_start="2023-08-15", maxlags=L) for L in [7, 14, 28]]

    # Sensitivity 2: Pre-period baseline start sensitivity (08-01 / 08-15 / 09-01)
    base_sens_vol = [run_paired_did(paired_did, "total_volume_usd", "STIP_ACTIVE", pre_start=ps, maxlags=14) for ps in ["2023-08-01", "2023-08-15", "2023-09-01"]]
    base_sens_fee = [run_paired_did(paired_did, "total_fee_usd", "STIP_ACTIVE", pre_start=ps, maxlags=14) for ps in ["2023-08-01", "2023-08-15", "2023-09-01"]]

    pt_vol = pretrend_and_placebo(paired_did, "total_volume_usd", pre_start="2023-08-15", maxlags=14)
    pt_fee = pretrend_and_placebo(paired_did, "total_fee_usd", pre_start="2023-08-15", maxlags=14)
    es_vol = monthly_event_study(paired_did, "total_volume_usd", maxlags=7)

    # Budget-cost valuation scenarios (real avg ARBUSDT close price during STIP window)
    avg_arb_stip = float(paired_did[paired_did["incentive_regime"] == "STIP_ACTIVE"]["arb_close_usd"].dropna().mean())
    stip_fee_inc = fee_res[0]["incremental_usd"]
    stip_fee_lo = fee_res[0]["incremental_ci95_lo_usd"]
    stip_fee_hi = fee_res[0]["incremental_ci95_hi_usd"]
    stip_vol_inc = vol_res[0]["incremental_usd"]

    scenarios = []
    for name, arb_m in [("Conservative Direct (8M ARB)", 8e6), ("Mid Direct Trading+LP (10M ARB)", 10e6), ("Full STIP Grant Budget (12M ARB)", 12e6)]:
        cost_usd = arb_m * avg_arb_stip
        gross_rec = stip_fee_inc / cost_usd
        proto_rec = (stip_fee_inc * PROTOCOL_AND_STAKER_FEE_SHARE) / cost_usd
        scenarios.append({
            "scenario": name,
            "budget_usd": round(cost_usd, 2),
            "vol_per_usd": round(stip_vol_inc / cost_usd, 1),
            "gross_fee_recovery_pct": round(gross_rec * 100, 1),
            "gross_fee_recovery_ci95": [round(stip_fee_lo / cost_usd * 100, 1), round(stip_fee_hi / cost_usd * 100, 1)],
            "protocol_staker_recovery_pct": round(proto_rec * 100, 1),
        })

    # Chart 3: Paired-Difference DiD & Event Study
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    fig.suptitle("GMX v2 Natural Experiment DiD (Paired Arbitrum - Avalanche Series, HAC Lag=14)", fontsize=13, fontweight="bold")

    ax = axes[0, 0]
    p_plot = paired_did[paired_did["date_utc"] >= "2023-08-15"].copy()
    ax.plot(p_plot["date_utc"], p_plot["diff_log_total_volume_usd"].rolling(14, min_periods=7).mean(), color="#2563eb", linewidth=2, label="14d Avg log1p(Vol_Arb) - log1p(Vol_Avax)")
    pre_mean_diff = p_plot[p_plot["incentive_regime"] == "PRE_STIP"]["diff_log_total_volume_usd"].mean()
    ax.axhline(pre_mean_diff, color="gray", linestyle="--", label=f"Pre-STIP Mean ({pre_mean_diff:.2f})")
    ax.axvspan(pd.Timestamp("2023-11-08"), pd.Timestamp("2024-03-29"), color="#22c55e", alpha=0.14, label="STIP Active")
    ax.axvspan(pd.Timestamp("2024-06-16"), pd.Timestamp("2024-09-15"), color="#a855f7", alpha=0.12, label="STIP-Bridge / LTIPP")
    ax.set_ylabel("Paired Log-Volume Spread")
    ax.set_title("Paired Cross-Chain Volume Spread Over Time")
    ax.legend(fontsize=7.5, loc="upper right")
    ax.grid(alpha=0.25)

    ax = axes[0, 1]
    ax.plot(p_plot["date_utc"], p_plot["diff_log_total_fee_usd"].rolling(14, min_periods=7).mean(), color="#10b981", linewidth=2, label="14d Avg log1p(Fee_Arb) - log1p(Fee_Avax)")
    pre_mean_fee = p_plot[p_plot["incentive_regime"] == "PRE_STIP"]["diff_log_total_fee_usd"].mean()
    ax.axhline(pre_mean_fee, color="gray", linestyle="--", label=f"Pre-STIP Mean ({pre_mean_fee:.2f})")
    ax.axvspan(pd.Timestamp("2023-11-08"), pd.Timestamp("2024-03-29"), color="#22c55e", alpha=0.14)
    ax.axvspan(pd.Timestamp("2024-06-16"), pd.Timestamp("2024-09-15"), color="#a855f7", alpha=0.12)
    ax.set_ylabel("Paired Log-Fee Spread")
    ax.set_title("Paired Cross-Chain Protocol Fee Spread Over Time")
    ax.legend(fontsize=7.5, loc="upper right")
    ax.grid(alpha=0.25)

    # Panel 3: Monthly Event Study (Relative to STIP launch, ref = -1)
    ax = axes[1, 0]
    ax.errorbar(es_vol["rel_month"], es_vol["beta"], yerr=1.96 * es_vol["se"], fmt="o-", color="#2563eb", capsize=3, linewidth=1.8)
    ax.axhline(0, color="black", linestyle="--", linewidth=0.9)
    ax.axvline(-0.5, color="#dc2626", linestyle=":", linewidth=1.2, label="STIP Launch (2023-11-08)")
    ax.set_xlabel("30-Day Bins Relative to STIP Launch (Ref = -1)")
    ax.set_ylabel("Log-Diff Treatment Effect (95% HAC CI)")
    ax.set_title("Event Study: Dynamic Volume Spread vs. Pre-STIP Month -1")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 4: Budget Scenarios — Gross Fee Recovery vs Protocol+Staker (37%) Recovery
    ax = axes[1, 1]
    sx = np.arange(len(scenarios))
    ax.bar(sx - 0.18, [s["gross_fee_recovery_pct"] for s in scenarios], width=0.35, color="#2563eb", alpha=0.88, label="Gross Fee Recovery % (100% Pool+Proto)")
    ax.bar(sx + 0.18, [s["protocol_staker_recovery_pct"] for s in scenarios], width=0.35, color="#f59e0b", alpha=0.88, label="Protocol+Staker Share Recovery % (37%)")
    ax.axhline(100, color="#dc2626", linestyle="--", linewidth=1, label="100% Breakeven")
    ax.set_xticks(sx)
    ax.set_xticklabels(["8M ARB\n($12.9M)", "10M ARB\n($16.2M)", "12M ARB\n($19.4M)"], fontsize=8.5)
    ax.set_ylabel("Cost Recovery Ratio (%)")
    ax.set_title(f"STIP Budget Cost Recovery Scenarios (Avg ARB=${avg_arb_stip:.2f})")
    ax.legend(fontsize=7.5)
    ax.grid(axis="y", alpha=0.25)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(FIG_DIR / "fig03_incentive_did_roi.png", dpi=180)
    plt.close(fig)

    # Write Audit-Hardened Markdown Report
    md = [
        "# Incentive Program Causal Evaluation & Budget Recovery Report (`INCENTIVE_DID_ROI_REPORT.md`)",
        "",
        "> **Methodology & Identification Caveats (P0-4 & P0-5)**:",
        "> - Constructs **date-paired cross-chain difference series** `Δy_t = log1p(Y_arb,t) - log1p(Y_avax,t)` (and level difference `ΔY_t = Y_arb,t - Y_avax,t`) on 100% real daily GMX v2 data, with **Newey-West HAC SEs** (primary `lag=14`, sensitivity `7/14/28`).",
        "> - **Important Causal Limit**: Because only **1 treated chain (Arbitrum)** and **1 control chain (Avalanche)** exist, standard errors reflect time-series autocorrelation rather than cross-sectional cluster uncertainty. Chain-specific shocks (e.g., Arbitrum ecosystem airdrop/DeFi booms, concurrent non-GMX incentives, or Avalanche liquidity shifts) cannot be fully separated. Failing to reject parallel pre-trends (`p > 0.05`) is a **necessary diagnostic, NOT proof of causal identification**.",
        "",
        "## 1. Pre-Trend Diagnostic & In-Time Placebo Test (`2023-08-15` to `2023-11-07`, HAC lag=14)",
        "",
        "| Paired Log-Diff Outcome | Pre-Trend Slope (`95% CI`) | Pre-Trend p-val | In-Time Placebo (`2023-09-25`) β (SE) | Placebo p-val |",
        "| --- | --- | ---: | --- | ---: |",
        f"| Volume (`Δlog1p`) | `{pt_vol['slope']:+.5f}` (`[{pt_vol['slope_ci95'][0]:+.5f}, {pt_vol['slope_ci95'][1]:+.5f}]`) | `{pt_vol['slope_pval']:.4f}` | `{pt_vol['placebo_beta']:+.4f}` (`{pt_vol['placebo_se']:.4f}`) | `{pt_vol['placebo_pval']:.4f}` |",
        f"| Protocol Fees (`Δlog1p`) | `{pt_fee['slope']:+.5f}` (`[{pt_fee['slope_ci95'][0]:+.5f}, {pt_fee['slope_ci95'][1]:+.5f}]`) | `{pt_fee['slope_pval']:.4f}` | `{pt_fee['placebo_beta']:+.4f}` (`{pt_fee['placebo_se']:.4f}`) | `{pt_fee['placebo_pval']:.4f}` |",
        "",
        "## 2. Paired-Difference DiD Results (Log & Level Specifications, HAC lag=14)",
        "",
        "### A. Daily Volume (`total_volume_usd`)",
        "",
        "| Regime | Log DiD β (HAC SE) | p-val | Implied % Lift (95% CI) | Level DiD ($M/day, p-val) | Incremental Vol $B (95% CI) |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for r in vol_res:
        md.append(
            f"| `{r['regime']}` | `{r['beta_log']:+.4f}` (`{r['se_hac']:.4f}`) | `{r['p_value']:.4f}` | "
            f"**`{r['pct_lift']:+.1f}%`** (`[{r['ci95_lo_pct']:+.1f}%, {r['ci95_hi_pct']:+.1f}%]`) | "
            f"`${r['level_did_usd_per_day']/1e6:+.1f}M` (`p={r['level_p_value']:.4f}`) | "
            f"`${r['incremental_usd']/1e9:+.2f}B` (`[${r['incremental_ci95_lo_usd']/1e9:+.2f}B, ${r['incremental_ci95_hi_usd']/1e9:+.2f}B]`) |"
        )

    md += [
        "",
        "### B. Daily Protocol Fees (`total_fee_usd`)",
        "",
        "| Regime | Log DiD β (HAC SE) | p-val | Implied % Lift (95% CI) | Level DiD ($K/day, p-val) | Incremental Fees $M (95% CI) |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for r in fee_res:
        md.append(
            f"| `{r['regime']}` | `{r['beta_log']:+.4f}` (`{r['se_hac']:.4f}`) | `{r['p_value']:.4f}` | "
            f"**`{r['pct_lift']:+.1f}%`** (`[{r['ci95_lo_pct']:+.1f}%, {r['ci95_hi_pct']:+.1f}%]`) | "
            f"`${r['level_did_usd_per_day']/1e3:+.1f}K` (`p={r['level_p_value']:.4f}`) | "
            f"`${r['incremental_usd']/1e6:+.2f}M` (`[${r['incremental_ci95_lo_usd']/1e6:+.2f}M, ${r['incremental_ci95_hi_usd']/1e6:+.2f}M]`) |"
        )

    md += [
        "",
        "## 3. Robustness Checks: HAC Lag (`7/14/28d`) & Pre-Period Baseline Sensitivity (`STIP_ACTIVE`)",
        "",
        "| Sensitivity Dimension | Setting | Volume β (SE, p-val) | Fee β (SE, p-val) |",
        "| --- | --- | --- | --- |",
    ]
    for rv, rf in zip(lag_sens_vol, lag_sens_fee):
        md.append(f"| HAC Max Lags | `{rv['maxlags']}d` | `{rv['beta_log']:+.4f}` (`{rv['se_hac']:.4f}`, `p={rv['p_value']:.4f}`) | `{rf['beta_log']:+.4f}` (`{rf['se_hac']:.4f}`, `p={rf['p_value']:.4f}`) |")
    for rv, rf in zip(base_sens_vol, base_sens_fee):
        md.append(f"| Pre-Period Start | `{rv['pre_start']}` | `{rv['beta_log']:+.4f}` (`{rv['se_hac']:.4f}`, `p={rv['p_value']:.4f}`) | `{rf['beta_log']:+.4f}` (`{rf['se_hac']:.4f}`, `p={rf['p_value']:.4f}`) |")

    md += [
        "",
        "## 4. STIP Budget Cost Recovery Scenarios (Not Net ROI)",
        "",
        f"> **Cost Valuation Note**: Because transaction-level ARB disbursement & clawback ledgers are not ingested here, costs are valued under **public budget allocation scenarios** using the real STIP-window average Binance `ARBUSDT` daily close (`${avg_arb_stip:.4f}`). Under GMX v2's public fee split (63% GM LPs / 27% GMX Stakers / 10% Protocol Treasury), **Gross Fee Recovery** includes LP fees and is **NOT protocol net ROI**; **Protocol+Staker Recovery (37%)** reflects fees retained outside LPs.",
        "",
        "| Budget Scenario | Budget Cost ($M) | Incremental Vol / $1 | Gross Fee Recovery % (95% CI) | Protocol+Staker (37%) Recovery % |",
        "| --- | ---: | ---: | --- | ---: |",
    ]
    for s in scenarios:
        md.append(
            f"| {s['scenario']} | `${s['budget_usd']/1e6:.2f}M` | `${s['vol_per_usd']:,.1f}` | "
            f"**`{s['gross_fee_recovery_pct']:.1f}%`** (`[{s['gross_fee_recovery_ci95'][0]:.1f}%, {s['gross_fee_recovery_ci95'][1]:.1f}%]`) | "
            f"`{s['protocol_staker_recovery_pct']:.1f}%` |"
        )

    md += [
        "",
        "![Incentive DiD & Event Study](figures/fig03_incentive_did_roi.png)",
    ]
    (REPORT_DIR / "INCENTIVE_DID_ROI_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    metrics = {
        "stip_vol_did_log_beta": vol_res[0]["beta_log"],
        "stip_vol_did_hac14_pval": vol_res[0]["p_value"],
        "stip_vol_level_did_m_day": round(vol_res[0]["level_did_usd_per_day"] / 1e6, 2),
        "stip_fee_did_log_beta": fee_res[0]["beta_log"],
        "stip_fee_did_hac14_pval": fee_res[0]["p_value"],
        "stip_incremental_fee_usd": stip_fee_inc,
        "stip_incremental_fee_ci95": [stip_fee_lo, stip_fee_hi],
        "mid_10m_gross_fee_recovery_pct": scenarios[1]["gross_fee_recovery_pct"],
        "mid_10m_proto_staker_recovery_pct": scenarios[1]["protocol_staker_recovery_pct"],
        "placebo_vol_pval": pt_vol["placebo_pval"],
    }
    print("[DID_AUDIT]", json.dumps(metrics))
    return metrics


if __name__ == "__main__":
    run()
