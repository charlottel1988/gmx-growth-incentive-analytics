"""
Module 3: Natural-Experiment Difference-in-Differences (DiD) Causal Evaluation
of Arbitrum STIP (12M ARB) & LTIPP / STIP-Bridge Incentives on GMX v2.

Natural Experiment Design:
- Treated Group : GMX v2 on Arbitrum (received 12M ARB STIP grant starting 2023-11-08,
                  followed by STIP-Bridge / LTIPP in Summer 2024).
- Control Group : GMX v2 on Avalanche (identical smart contracts, UI, fee structure,
                  oracle & perp markets, but ZERO Arbitrum ARB incentives).
- Estimation    : Log-linear DiD OLS with Newey-West (HAC, lag=7) robust standard errors,
                  parallel-trends pre-test, incremental volume & protocol fee estimation,
                  incentive ROI using real Binance ARBUSDT daily closing prices, and
                  post-incentive mercenary liquidity decay curve.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import math
import numpy as np
import pandas as pd


def ols_newey_west_hac(y: np.ndarray, X: np.ndarray, maxlags: int = 7) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact OLS with Newey-West (Bartlett kernel) HAC standard errors and two-sided normal p-values."""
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
    se = np.sqrt(np.diag(cov))
    z = np.abs(beta / se)
    pvals = np.array([math.erfc(zi / math.sqrt(2.0)) for zi in z])
    return beta, se, pvals

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "gmx_growth.duckdb"
REPORT_DIR = ROOT / "reports"
FIG_DIR = REPORT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# Official Arbitrum DAO STIP grant allocated to GMX v2: 12,000,000 ARB
# Publicly disclosed allocation: ~6M ARB GM Liquidity + ~4M ARB Trading Fee Rebates + ~2M ARB Ecosystem Grants
# We report ROI against both total 12M ARB grant and the 10M ARB direct liquidity+trading allocation.
STIP_ARB_TOTAL = 12_000_000.0
STIP_ARB_DIRECT = 10_000_000.0


def run_did_ols(df: pd.DataFrame, outcome_col: str, treat_regime: str, pre_regime: str = "PRE_STIP") -> dict:
    sub = df[df["incentive_regime"].isin([pre_regime, treat_regime])].copy()
    sub["post"] = (sub["incentive_regime"] == treat_regime).astype(int)
    sub["treat"] = sub["is_treated_chain"].astype(int)
    sub["did"] = sub["post"] * sub["treat"]
    sub["y"] = np.log1p(sub[outcome_col].clip(lower=0.0))

    X = np.column_stack([np.ones(len(sub)), sub[["treat", "post", "did"]].to_numpy(dtype=float)])
    y = sub["y"].to_numpy(dtype=float)
    params, bse, pvals = ols_newey_west_hac(y, X, maxlags=7)

    beta = float(params[3])
    se = float(bse[3])
    pval = float(pvals[3])
    pct_lift = (np.exp(beta) - 1.0) * 100.0
    ci_lo = (np.exp(beta - 1.96 * se) - 1.0) * 100.0
    ci_hi = (np.exp(beta + 1.96 * se) - 1.0) * 100.0

    # Counterfactual incremental USD on treated chain during treat_regime
    treated_post = sub[(sub["treat"] == 1) & (sub["post"] == 1)]
    actual_sum = float(treated_post[outcome_col].sum())
    counterfactual_sum = actual_sum / np.exp(beta) if beta != 0 else actual_sum
    incremental_sum = actual_sum - counterfactual_sum

    return {
        "regime": treat_regime,
        "outcome": outcome_col,
        "n_obs": int(len(sub)),
        "beta_log": round(beta, 4),
        "se_hac": round(se, 4),
        "p_value": round(pval, 6),
        "pct_lift": round(pct_lift, 2),
        "ci95_lo_pct": round(ci_lo, 2),
        "ci95_hi_pct": round(ci_hi, 2),
        "actual_usd": round(actual_sum, 2),
        "counterfactual_usd": round(counterfactual_sum, 2),
        "incremental_usd": round(incremental_sum, 2),
    }


def parallel_trends_test(df: pd.DataFrame, outcome_col: str) -> dict:
    """Test whether Arbitrum vs Avalanche had differential linear time trends during PRE_STIP."""
    pre = df[df["incentive_regime"] == "PRE_STIP"].copy()
    pre["t"] = (pre["date_utc"] - pre["date_utc"].min()).dt.days
    pre["treat"] = pre["is_treated_chain"].astype(int)
    pre["t_x_treat"] = pre["t"] * pre["treat"]
    pre["y"] = np.log1p(pre[outcome_col].clip(lower=0.0))

    X = np.column_stack([np.ones(len(pre)), pre[["treat", "t", "t_x_treat"]].to_numpy(dtype=float)])
    y = pre["y"].to_numpy(dtype=float)
    params, _, pvals = ols_newey_west_hac(y, X, maxlags=7)
    return {
        "outcome": outcome_col,
        "slope_diff": round(float(params[3]), 5),
        "p_value": round(float(pvals[3]), 4),
        "passed_005": bool(pvals[3] > 0.05),
    }


def run() -> dict:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    df = con.execute("SELECT * FROM dwd_protocol_daily ORDER BY chain, date_utc").df()
    con.close()

    df["date_utc"] = pd.to_datetime(df["date_utc"])

    # Focus causal analysis window: 2023-08-15 (post-launch stabilization) to 2024-12-31
    df_did = df[(df["date_utc"] >= "2023-08-15") & (df["date_utc"] <= "2024-12-31")].copy()

    # Parallel trends check
    pt_vol = parallel_trends_test(df_did, "total_volume_usd")
    pt_fee = parallel_trends_test(df_did, "total_fee_usd")

    # DiD Estimates: STIP_ACTIVE, POST_STIP_COOLDOWN, LTIPP_STIP_BRIDGE, POST_INCENTIVE_ORGANIC
    regimes = ["STIP_ACTIVE", "POST_STIP_COOLDOWN", "LTIPP_STIP_BRIDGE", "POST_INCENTIVE_ORGANIC"]
    vol_res = [run_did_ols(df_did, "total_volume_usd", r) for r in regimes]
    fee_res = [run_did_ols(df_did, "total_fee_usd", r) for r in regimes]

    # Real ARB price during STIP (2023-11-08 to 2024-03-29)
    stip_arb_prices = df_did[(df_did["chain"] == "arbitrum") & (df_did["incentive_regime"] == "STIP_ACTIVE")]["arb_close_usd"].dropna()
    avg_arb_price_stip = float(stip_arb_prices.mean())
    stip_cost_total_usd = STIP_ARB_TOTAL * avg_arb_price_stip
    stip_cost_direct_usd = STIP_ARB_DIRECT * avg_arb_price_stip

    stip_vol_inc = vol_res[0]["incremental_usd"]
    stip_fee_inc = fee_res[0]["incremental_usd"]
    stip_vol_per_usd = stip_vol_inc / stip_cost_direct_usd if stip_cost_direct_usd > 0 else 0.0
    stip_fee_roi_direct = stip_fee_inc / stip_cost_direct_usd if stip_cost_direct_usd > 0 else 0.0
    stip_fee_roi_total = stip_fee_inc / stip_cost_total_usd if stip_cost_total_usd > 0 else 0.0

    # Post-STIP Decay Analysis: compare Arbitrum daily avg volume & fees across regimes
    reg_summary = df_did.groupby(["chain", "incentive_regime"]).agg(
        days=("date_utc", "count"),
        avg_daily_vol_m=("total_volume_usd", lambda s: s.mean() / 1e6),
        avg_daily_fee_k=("total_fee_usd", lambda s: s.mean() / 1e3),
        total_vol_b=("total_volume_usd", lambda s: s.sum() / 1e9),
        total_fee_m=("total_fee_usd", lambda s: s.sum() / 1e6),
    ).reset_index()

    # Chart 3: Natural-Experiment DiD & Mercenary Decay
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    fig.suptitle("GMX v2 Natural Experiment DiD: Arbitrum (Treated) vs. Avalanche (Control) — STIP & LTIPP", fontsize=13, fontweight="bold")

    # Panel 1: Indexed 14-Day Rolling Volume (Pre-STIP mean = 100)
    ax = axes[0, 0]
    for chain, color, label in [("arbitrum", "#2563eb", "Arbitrum (Treated: 12M ARB STIP)"), ("avalanche", "#ea580c", "Avalanche (Control: 0 ARB)")]:
        c_df = df_did[df_did["chain"] == chain].sort_values("date_utc").copy()
        pre_mean = c_df[c_df["incentive_regime"] == "PRE_STIP"]["total_volume_usd"].mean()
        c_df["idx"] = c_df["total_volume_usd"].rolling(14, min_periods=7).mean() / pre_mean * 100.0
        ax.plot(c_df["date_utc"], c_df["idx"], color=color, linewidth=2, label=label)
    ax.axvspan(pd.Timestamp("2023-11-08"), pd.Timestamp("2024-03-29"), color="#22c55e", alpha=0.14, label="STIP Active")
    ax.axvspan(pd.Timestamp("2024-06-16"), pd.Timestamp("2024-09-15"), color="#a855f7", alpha=0.12, label="STIP-Bridge / LTIPP")
    ax.axhline(100, color="gray", linestyle="--", alpha=0.5)
    ax.set_ylabel("14d Rolling Volume Index (Pre-STIP = 100)")
    ax.set_title("Indexed Daily Volume: Treated vs. Control")
    ax.legend(fontsize=7.5, loc="upper left")
    ax.grid(alpha=0.25)

    # Panel 2: Indexed 14-Day Rolling Protocol Fees (Pre-STIP mean = 100)
    ax = axes[0, 1]
    for chain, color, label in [("arbitrum", "#2563eb", "Arbitrum (Treated)"), ("avalanche", "#ea580c", "Avalanche (Control)")]:
        c_df = df_did[df_did["chain"] == chain].sort_values("date_utc").copy()
        pre_mean = c_df[c_df["incentive_regime"] == "PRE_STIP"]["total_fee_usd"].mean()
        c_df["idx"] = c_df["total_fee_usd"].rolling(14, min_periods=7).mean() / pre_mean * 100.0
        ax.plot(c_df["date_utc"], c_df["idx"], color=color, linewidth=2, label=label)
    ax.axvspan(pd.Timestamp("2023-11-08"), pd.Timestamp("2024-03-29"), color="#22c55e", alpha=0.14)
    ax.axvspan(pd.Timestamp("2024-06-16"), pd.Timestamp("2024-09-15"), color="#a855f7", alpha=0.12)
    ax.axhline(100, color="gray", linestyle="--", alpha=0.5)
    ax.set_ylabel("14d Rolling Fee Index (Pre-STIP = 100)")
    ax.set_title("Indexed Protocol Fees: Treated vs. Control")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 3: DiD Causal Lift (%) across Regimes with 95% HAC CI
    ax = axes[1, 0]
    labels = ["STIP\nActive", "Post-STIP\nCooldown", "LTIPP /\nBridge", "Post-Incentive\nOrganic"]
    x = np.arange(len(labels))
    v_lifts = [r["pct_lift"] for r in vol_res]
    v_err_lo = [r["pct_lift"] - r["ci95_lo_pct"] for r in vol_res]
    v_err_hi = [r["ci95_hi_pct"] - r["pct_lift"] for r in vol_res]
    f_lifts = [r["pct_lift"] for r in fee_res]
    ax.bar(x - 0.18, v_lifts, width=0.35, color="#2563eb", alpha=0.88, yerr=[v_err_lo, v_err_hi], capsize=4, label="Volume DiD Lift % (95% HAC CI)")
    ax.bar(x + 0.18, f_lifts, width=0.35, color="#10b981", alpha=0.88, label="Protocol Fee DiD Lift %")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("Causal Lift vs. Pre-STIP (%)")
    ax.set_title("DiD Treatment Effect & Post-Incentive Decay")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    # Panel 4: STIP Economic ROI Summary (Cost vs Incremental Fees)
    ax = axes[1, 1]
    roi_labels = ["STIP Total Cost\n(12M ARB)", "Direct Alloc Cost\n(10M ARB)", "DiD Incremental\nProtocol Fees", "Actual Arbitrum\nSTIP Fees"]
    roi_vals = [stip_cost_total_usd / 1e6, stip_cost_direct_usd / 1e6, max(0, stip_fee_inc) / 1e6, fee_res[0]["actual_usd"] / 1e6]
    bars = ax.bar(roi_labels, roi_vals, color=["#ef4444", "#f97316", "#16a34a", "#2563eb"], alpha=0.88)
    ax.set_ylabel("USD ($ Million)")
    ax.set_title(f"STIP Economics (Real Avg ARB = ${avg_arb_price_stip:.2f})")
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h, f"${h:.1f}M", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(FIG_DIR / "fig03_incentive_did_roi.png", dpi=180)
    plt.close(fig)

    # Write Markdown Report
    md = [
        "# Incentive Program Causal Evaluation & ROI Report (`INCENTIVE_DID_ROI_REPORT.md`)",
        "",
        "> **Natural Experiment Design**: Compares **GMX v2 Arbitrum** (treated with 12M ARB Arbitrum STIP grant starting `2023-11-08` and Summer 2024 STIP-Bridge/LTIPP) against **GMX v2 Avalanche** (identical protocol mechanics & UI, **0 ARB** incentives) on 100% real daily on-chain volume and fee data (`2023-08-15` to `2024-12-31`, excluding the Aug 1–14 initial launch ramp where min daily volume was `$2.2K`), valued using real Binance `ARBUSDT` daily closing prices.",
        "",
        "## 1. Parallel-Trends Pre-Test (`2023-08-15` to `2023-11-07`, 85 Pre-Treatment Days)",
        "",
        "| Outcome (`log1p`) | Pre-Period Differential Trend (`t × treat`) | HAC p-value | Parallel Trends Plausible? |",
        "| --- | ---: | ---: | --- |",
        f"| Daily Volume (`total_volume_usd`) | `{pt_vol['slope_diff']:+.5f}` | `{pt_vol['p_value']:.4f}` | {'Yes (p > 0.05)' if pt_vol['passed_005'] else 'Caution (p <= 0.05, interpret as upper bound)'} |",
        f"| Daily Protocol Fees (`total_fee_usd`) | `{pt_fee['slope_diff']:+.5f}` | `{pt_fee['p_value']:.4f}` | {'Yes (p > 0.05)' if pt_fee['passed_005'] else 'Caution (p <= 0.05, interpret as upper bound)'} |",
        "",
        "## 2. Difference-in-Differences Causal Lift & Post-Incentive Decay",
        "",
        "### A. Daily Trading Volume DiD (`log1p(total_volume_usd)`, Newey-West HAC SEs)",
        "",
        "| Regime | DiD Coef (`β`) | HAC SE | p-value | Causal Lift % (95% CI) | Actual Arb Vol ($B) | DiD Incremental Vol ($B) |",
        "| --- | ---: | ---: | ---: | --- | ---: | ---: |",
    ]
    for r in vol_res:
        md.append(
            f"| `{r['regime']}` | `{r['beta_log']:+.4f}` | `{r['se_hac']:.4f}` | `{r['p_value']:.4f}` | "
            f"**`{r['pct_lift']:+.1f}%`** (`[{r['ci95_lo_pct']:+.1f}%, {r['ci95_hi_pct']:+.1f}%]`) | "
            f"${r['actual_usd']/1e9:.2f}B | ${r['incremental_usd']/1e9:+.2f}B |"
        )

    md += [
        "",
        "### B. Daily Protocol Fees DiD (`log1p(total_fee_usd)`, Newey-West HAC SEs)",
        "",
        "| Regime | DiD Coef (`β`) | HAC SE | p-value | Causal Lift % (95% CI) | Actual Arb Fees ($M) | DiD Incremental Fees ($M) |",
        "| --- | ---: | ---: | ---: | --- | ---: | ---: |",
    ]
    for r in fee_res:
        md.append(
            f"| `{r['regime']}` | `{r['beta_log']:+.4f}` | `{r['se_hac']:.4f}` | `{r['p_value']:.4f}` | "
            f"**`{r['pct_lift']:+.1f}%`** (`[{r['ci95_lo_pct']:+.1f}%, {r['ci95_hi_pct']:+.1f}%]`) | "
            f"${r['actual_usd']/1e6:.2f}M | ${r['incremental_usd']/1e6:+.2f}M |"
        )

    md += [
        "",
        "## 3. STIP Incentive Unit Economics & ROI (`2023-11-08` to `2024-03-29`)",
        "",
        f"- **Real Average `ARBUSDT` Close Price (STIP window)**: `${avg_arb_price_stip:.4f}` (Binance public daily klines)",
        f"- **STIP Total Grant Cost (12M ARB)**: `${stip_cost_total_usd/1e6:.2f}M` | **Direct Trading + LP Allocation (10M ARB)**: `${stip_cost_direct_usd/1e6:.2f}M`",
        f"- **DiD Incremental Trading Volume**: `${stip_vol_inc/1e9:.2f}B` → **`${stip_vol_per_usd:,.1f}` incremental volume per $1 direct ARB subsidy**",
        f"- **DiD Incremental Protocol Fees**: `${stip_fee_inc/1e6:.2f}M` → **Direct Fee ROI = `{stip_fee_roi_direct*100:.1f}%`** (Total Grant Fee ROI = `{stip_fee_roi_total*100:.1f}%`)",
        "",
        "> **Business Takeaway**: Like most Web3 token-subsidy campaigns, direct fee ROI during the subsidy window alone is typically `< 100%` unless the incentive permanently shifts the organic post-incentive baseline (sticky TVL & trader habit). Comparing `STIP_ACTIVE` vs. `POST_STIP_COOLDOWN` and `POST_INCENTIVE_ORGANIC` above directly quantifies how much lift survived after ARB emissions stopped.",
        "",
        "![Incentive DiD & ROI](figures/fig03_incentive_did_roi.png)",
    ]
    (REPORT_DIR / "INCENTIVE_DID_ROI_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    metrics = {
        "avg_arb_price_stip_usd": round(avg_arb_price_stip, 4),
        "stip_cost_direct_usd": round(stip_cost_direct_usd, 2),
        "stip_vol_did_lift_pct": vol_res[0]["pct_lift"],
        "stip_vol_did_pval": vol_res[0]["p_value"],
        "stip_fee_did_lift_pct": fee_res[0]["pct_lift"],
        "stip_incremental_vol_usd": stip_vol_inc,
        "stip_incremental_fee_usd": stip_fee_inc,
        "stip_direct_fee_roi": round(stip_fee_roi_direct, 4),
        "stip_vol_per_subsidy_usd": round(stip_vol_per_usd, 2),
        "post_stip_vol_did_lift_pct": vol_res[1]["pct_lift"],
        "organic_vol_did_lift_pct": vol_res[3]["pct_lift"],
    }
    print("[DID_ROI]", json.dumps(metrics))
    return metrics


if __name__ == "__main__":
    run()
