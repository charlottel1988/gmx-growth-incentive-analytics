"""
Generate a data-grounded A/B Experiment Design Document (`reports/AB_EXPERIMENT_DESIGN.md`)
using REAL baseline rates and variance from the GMX v2 Arbitrum warehouse (zero synthetic numbers).

Proposed Experiment:
  "Tiered Anti-Sybil Rebate & Onboarding Milestone Policy"
  - Control : Current flat referral discount/rebate with no self-referral block or activation milestone.
  - Treatment: (a) Hard block on self-referral rebates (trader == affiliate),
               (b) Redirect recovered subsidy into a D7 second-trade fee-rebate boost (+5% extra discount on 2nd–5th trades within 7 days).
"""

from __future__ import annotations

import math
from pathlib import Path

import duckdb
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "gmx_growth.duckdb"
OUT_PATH = ROOT / "reports" / "AB_EXPERIMENT_DESIGN.md"


def sample_size_two_proportions(p0: float, mde_abs: float, alpha: float = 0.05, power: float = 0.80) -> int:
    p1 = p0 + mde_abs
    p_bar = 0.5 * (p0 + p1)
    nd = NormalDist()
    z_a = nd.inv_cdf(1 - alpha / 2)
    z_b = nd.inv_cdf(power)
    num = (z_a * math.sqrt(2 * p_bar * (1 - p_bar)) + z_b * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2
    return int(math.ceil(num / (mde_abs ** 2)))


def run() -> Path:
    con = duckdb.connect(str(DB_PATH), read_only=True)

    # Real baseline metrics strictly on the target External Affiliate / KOL cohort (excluding auto-bound protocol codes)
    n_bound_6m, n_conv_6m, p_conv, n_d7_elig, p_d7 = con.execute("""
        SELECT
            COUNT(*),
            SUM(converted_to_trade),
            AVG(converted_to_trade),
            COUNT(retained_d7),
            AVG(retained_d7)
        FROM ads_acquisition_funnel
        WHERE acquisition_source = 'External Affiliate / KOL'
    """).fetchone()

    weekly_new_bound = n_bound_6m / 26.0
    weekly_new_conv = n_conv_6m / 26.0

    self_ref_share = con.execute("""
        SELECT SUM(CASE WHEN risk_flag = 'SELF_REFERRAL_EXACT' THEN total_payout_usd ELSE 0 END)
               / NULLIF(SUM(total_payout_usd), 0)
        FROM ads_sybil_audit
    """).fetchone()[0]

    avg_vol_per_conv = con.execute("""
        SELECT AVG(total_volume_usd), STDDEV_SAMP(total_volume_usd)
        FROM ads_acquisition_funnel
        WHERE acquisition_source = 'External Affiliate / KOL' AND converted_to_trade = 1
    """).fetchone()

    con.close()

    # Power analysis table for D7 Repeat Rate (Primary Metric)
    rel_mdes = [0.05, 0.08, 0.10, 0.15]
    rows_d7 = []
    for rel in rel_mdes:
        abs_mde = p_d7 * rel
        n_per_arm = sample_size_two_proportions(p_d7, abs_mde)
        weeks = (2 * n_per_arm) / weekly_new_conv if weekly_new_conv > 0 else 0
        rows_d7.append((rel, abs_mde, n_per_arm, 2 * n_per_arm, weeks))

    # Power analysis table for Bind -> First Trade Conversion
    rows_conv = []
    for rel in rel_mdes:
        abs_mde = p_conv * rel
        n_per_arm = sample_size_two_proportions(p_conv, abs_mde)
        weeks = (2 * n_per_arm) / weekly_new_bound if weekly_new_bound > 0 else 0
        rows_conv.append((rel, abs_mde, n_per_arm, 2 * n_per_arm, weeks))

    md = [
        "# A/B Experiment Design: Next-Generation Referral & Onboarding Rebate Policy",
        "",
        "> **100% Real-Data Grounded**: All baseline rates, weekly traffic volumes, and variance parameters below are computed directly from the **External Affiliate / KOL cohort** of the 6-month GMX v2 Arbitrum census (`2026-06-01` to `2026-11-30`), explicitly excluding auto-bound GMX protocol discount codes so power calculations reflect the true target population.",
        "",
        "## 1. Business Hypothesis & Treatment Design",
        "",
        f"- **Observed Problem**: Exact self-referrals (`trader == affiliate`) consume `{self_ref_share*100:.2f}%` of referral subsidy payouts without bringing incremental new users, while new bound traders exhibit a `{p_conv*100:.2f}%` bind-to-first-trade conversion rate and `{p_d7*100:.2f}%` D7 repeat rate.",
        "- **Hypothesis**: Reallocating blocked self-referral rebates into a **D7 Activation Milestone** (+5% extra fee discount on a new trader's 2nd–5th trades within 7 days of first trade) will significantly increase **D7 Repeat Trading Rate** without increasing net subsidy cost per $1M volume.",
        "- **Randomization Unit**: **New Trader Wallet Address** (bucketed via deterministic hash `SHA256(wallet + salt) % 2` upon first referral binding) for onboarding incentive; **Affiliate Cluster Randomization** if testing affiliate-tier commission changes to prevent spillover.",
        "",
        "## 2. Real Baseline Parameters (`2026-06` to `2026-11`)",
        "",
        "| Parameter | Real Observed Value | Source Table |",
        "| --- | ---: | --- |",
        f"| Weekly Newly Bound Traders | `{weekly_new_bound:,.0f} / week` | `ads_acquisition_funnel` (`{n_bound_6m:,}` in 26w) |",
        f"| Weekly Newly Converted Traders | `{weekly_new_conv:,.0f} / week` | `ads_acquisition_funnel` (`{n_conv_6m:,}` in 26w) |",
        f"| Baseline Bind → First Trade Conv (`p0`) | `{p_conv*100:.2f}%` | `ads_acquisition_funnel` |",
        f"| Baseline D7 Repeat Rate (`p0`, calibrated) | `{p_d7*100:.2f}%` | `ads_acquisition_funnel` (`n={n_d7_elig:,}`) |",
        f"| Mean / Std 6M Volume per Converted Trader | `${avg_vol_per_conv[0]:,.0f}` / `${avg_vol_per_conv[1]:,.0f}` | Heavy right tail → use CUPED / Winsorized log-volume |",
        "",
        "## 3. Power Analysis & Required Runtime (`α = 0.05` two-sided, `Power = 80%`)",
        "",
        "### A. Primary Metric: D7 Repeat Trading Rate (among newly converted traders)",
        "",
        "| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample (2 Arms) | Est. Runtime (Weeks) |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    for rel, abs_mde, n_arm, n_tot, wks in rows_d7:
        md.append(f"| `+{rel*100:.0f}%` | `+{abs_mde*100:.2f} pp` | `{n_arm:,}` | `{n_tot:,}` | `{wks:.1f}w` |")

    md += [
        "",
        "### B. Secondary Metric: Bind → First Trade Conversion Rate",
        "",
        "| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample (2 Arms) | Est. Runtime (Weeks) |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    for rel, abs_mde, n_arm, n_tot, wks in rows_conv:
        md.append(f"| `+{rel*100:.0f}%` | `+{abs_mde*100:.2f} pp` | `{n_arm:,}` | `{n_tot:,}` | `{wks:.1f}w` |")

    md += [
        "",
        "## 4. Guardrail Metrics, SRM Check & Ship Criteria",
        "",
        "- **Sample Ratio Mismatch (SRM)**: Run daily Chi-Square goodness-of-fit test on 50/50 split (`p < 0.001` halts readout).",
        "- **Guardrail Metrics (Must NOT Degrade)**:",
        "  1. Net Protocol Fee Margin (bps) after rebates & milestone discounts (`delta >= -0.15 bps`).",
        "  2. Multi-wallet Sybil / Burst-Wash Rate (`delta <= +1.0 pp`).",
        "  3. Whale Churn Rate among `MATURE_CORE` traders.",
        "- **Variance Reduction for Revenue/Volume**: Because trader volume is extreme heavy-tailed (std >> mean), apply **99th-percentile winsorization** or **log1p(volume)** + **CUPED** pre-experiment covariate adjustment.",
        "- **Ship Decision**: Ship to 100% if Primary Metric (D7 Repeat Rate) achieves statistically significant lift (`p < 0.05`, 2-sided) with non-degrading net fee margin after full 14-day + 7-day maturation window.",
    ]
    OUT_PATH.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[AB_DESIGN] Saved {OUT_PATH}")
    return OUT_PATH


if __name__ == "__main__":
    run()
