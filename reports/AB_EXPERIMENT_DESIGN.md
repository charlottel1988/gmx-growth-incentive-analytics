# A/B Experiment Design: Next-Generation Referral & Onboarding Rebate Policy

> **100% Real-Data Grounded**: All baseline rates, weekly traffic volumes, and variance parameters below are computed directly from the 6-month GMX v2 Arbitrum census (`2026-06-01` to `2026-11-30`).

## 1. Business Hypothesis & Treatment Design

- **Observed Problem**: Exact self-referrals (`trader == affiliate`) consume `25.00%` of referral subsidy payouts without bringing incremental new users, while new bound traders exhibit a `1.57%` bind-to-first-trade conversion rate and `61.56%` D7 repeat rate.
- **Hypothesis**: Reallocating blocked self-referral rebates into a **D7 Activation Milestone** (+5% extra fee discount on a new trader's 2nd–5th trades within 7 days of first trade) will significantly increase **D7 Repeat Trading Rate** without increasing net subsidy cost per $1M volume.
- **Randomization Unit**: **New Trader Wallet Address** (bucketed via deterministic hash `SHA256(wallet + salt) % 2` upon first referral binding) for onboarding incentive; **Affiliate Cluster Randomization** if testing affiliate-tier commission changes to prevent spillover.

## 2. Real Baseline Parameters (`2026-06` to `2026-11`)

| Parameter | Real Observed Value | Source Table |
| --- | ---: | --- |
| Weekly Newly Bound Traders | `4,349 / week` | `ads_acquisition_funnel` (`113,073` in 26w) |
| Weekly Newly Converted Traders | `68 / week` | `ads_acquisition_funnel` (`1,775` in 26w) |
| Baseline Bind → First Trade Conv (`p0`) | `1.57%` | `ads_acquisition_funnel` |
| Baseline D7 Repeat Rate (`p0`, calibrated) | `61.56%` | `ads_acquisition_funnel` (`n=1,709`) |
| Mean / Std 6M Volume per Converted Trader | `$2,579,194` / `$22,829,855` | Heavy right tail → use CUPED / Winsorized log-volume |

## 3. Power Analysis & Required Runtime (`α = 0.05` two-sided, `Power = 80%`)

### A. Primary Metric: D7 Repeat Trading Rate (among newly converted traders)

| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample (2 Arms) | Est. Runtime (Weeks) |
| ---: | ---: | ---: | ---: | ---: |
| `+5%` | `+3.08 pp` | `3,858` | `7,716` | `113.0w` |
| `+8%` | `+4.92 pp` | `1,490` | `2,980` | `43.7w` |
| `+10%` | `+6.16 pp` | `946` | `1,892` | `27.7w` |
| `+15%` | `+9.23 pp` | `411` | `822` | `12.0w` |

### B. Secondary Metric: Bind → First Trade Conversion Rate

| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample (2 Arms) | Est. Runtime (Weeks) |
| ---: | ---: | ---: | ---: | ---: |
| `+5%` | `+0.08 pp` | `403,401` | `806,802` | `185.5w` |
| `+8%` | `+0.13 pp` | `159,846` | `319,692` | `73.5w` |
| `+10%` | `+0.16 pp` | `103,268` | `206,536` | `47.5w` |
| `+15%` | `+0.24 pp` | `46,971` | `93,942` | `21.6w` |

## 4. Guardrail Metrics, SRM Check & Ship Criteria

- **Sample Ratio Mismatch (SRM)**: Run daily Chi-Square goodness-of-fit test on 50/50 split (`p < 0.001` halts readout).
- **Guardrail Metrics (Must NOT Degrade)**:
  1. Net Protocol Fee Margin (bps) after rebates & milestone discounts (`delta >= -0.15 bps`).
  2. Multi-wallet Sybil / Burst-Wash Rate (`delta <= +1.0 pp`).
  3. Whale Churn Rate among `MATURE_CORE` traders.
- **Variance Reduction for Revenue/Volume**: Because trader volume is extreme heavy-tailed (std >> mean), apply **99th-percentile winsorization** or **log1p(volume)** + **CUPED** pre-experiment covariate adjustment.
- **Ship Decision**: Ship to 100% if Primary Metric (D7 Repeat Rate) achieves statistically significant lift (`p < 0.05`, 2-sided) with non-degrading net fee margin after full 14-day + 7-day maturation window.
