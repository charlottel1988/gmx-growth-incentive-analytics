# A/B Experiment Design: Next-Generation Referral & Onboarding Rebate Policy

> **100% Real-Data Grounded**: All baseline rates, weekly traffic volumes, and variance parameters below are computed directly from the **External Affiliate / KOL cohort** of the 6-month GMX v2 Arbitrum census (`2026-06-01` to `2026-11-30`), explicitly excluding auto-bound GMX protocol discount codes so power calculations reflect the true target population.

## 1. Business Hypothesis & Treatment Design

- **Observed Problem**: Exact self-referrals (`trader == affiliate`) consume `25.00%` of referral subsidy payouts without bringing incremental new users, while new bound traders exhibit a `86.21%` bind-to-first-trade conversion rate and `63.35%` D7 repeat rate.
- **Hypothesis**: Reallocating blocked self-referral rebates into a **D7 Activation Milestone** (+5% extra fee discount on a new trader's 2nd–5th trades within 7 days of first trade) will significantly increase **D7 Repeat Trading Rate** without increasing net subsidy cost per $1M volume.
- **Randomization Unit**: **New Trader Wallet Address** (bucketed via deterministic hash `SHA256(wallet + salt) % 2` upon first referral binding) for onboarding incentive; **Affiliate Cluster Randomization** if testing affiliate-tier commission changes to prevent spillover.

## 2. Real Baseline Parameters (`2026-06` to `2026-11`)

| Parameter | Real Observed Value | Source Table |
| --- | ---: | --- |
| Weekly Newly Bound Traders | `61 / week` | `ads_acquisition_funnel` (`1,588` in 26w) |
| Weekly Newly Converted Traders | `53 / week` | `ads_acquisition_funnel` (`1,369` in 26w) |
| Baseline Bind → First Trade Conv (`p0`) | `86.21%` | `ads_acquisition_funnel` |
| Baseline D7 Repeat Rate (`p0`, calibrated) | `63.35%` | `ads_acquisition_funnel` (`n=1,315`) |
| Mean / Std 6M Volume per Converted Trader | `$1,309,210` / `$9,422,751` | Heavy right tail → use CUPED / Winsorized log-volume |

## 3. Power Analysis & Required Runtime (`α = 0.05` two-sided, `Power = 80%`)

### A. Primary Metric: D7 Repeat Trading Rate (among newly converted traders)

| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample (2 Arms) | Est. Runtime (Weeks) |
| ---: | ---: | ---: | ---: | ---: |
| `+5%` | `+3.17 pp` | `3,563` | `7,126` | `135.3w` |
| `+8%` | `+5.07 pp` | `1,373` | `2,746` | `52.2w` |
| `+10%` | `+6.33 pp` | `871` | `1,742` | `33.1w` |
| `+15%` | `+9.50 pp` | `377` | `754` | `14.3w` |

### B. Secondary Metric: Bind → First Trade Conversion Rate

| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample (2 Arms) | Est. Runtime (Weeks) |
| ---: | ---: | ---: | ---: | ---: |
| `+5%` | `+4.31 pp` | `868` | `1,736` | `28.4w` |
| `+8%` | `+6.90 pp` | `305` | `610` | `10.0w` |
| `+10%` | `+8.62 pp` | `181` | `362` | `5.9w` |
| `+15%` | `+12.93 pp` | `63` | `126` | `2.1w` |

## 4. Guardrail Metrics, SRM Check & Ship Criteria

- **Sample Ratio Mismatch (SRM)**: Run daily Chi-Square goodness-of-fit test on 50/50 split (`p < 0.001` halts readout).
- **Guardrail Metrics (Must NOT Degrade)**:
  1. Net Protocol Fee Margin (bps) after rebates & milestone discounts (`delta >= -0.15 bps`).
  2. Multi-wallet Sybil / Burst-Wash Rate (`delta <= +1.0 pp`).
  3. Whale Churn Rate among `MATURE_CORE` traders.
- **Variance Reduction for Revenue/Volume**: Because trader volume is extreme heavy-tailed (std >> mean), apply **99th-percentile winsorization** or **log1p(volume)** + **CUPED** pre-experiment covariate adjustment.
- **Ship Decision**: Ship to 100% if Primary Metric (D7 Repeat Rate) achieves statistically significant lift (`p < 0.05`, 2-sided) with non-degrading net fee margin after full 14-day + 7-day maturation window.
