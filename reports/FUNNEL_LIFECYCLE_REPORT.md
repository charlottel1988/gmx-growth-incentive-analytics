# Acquisition Funnel, Retention & Lifecycle Report (`FUNNEL_LIFECYCLE_REPORT.md`)

> **Scope**: 100% census of GMX v2 Arbitrum first-time referral bindings (`2026-06-01` to `2026-11-30`) matched against real referral trade activity. Denominators for D7 (`first_trade <= 2026-11-23`) and D30 (`first_trade <= 2026-10-31`) are strictly right-censoring calibrated.

## 1. End-to-End Referral Acquisition Funnel

| Funnel Step | Numerator / Denominator | Rate | Wilson 95% CI |
| --- | ---: | ---: | --- |
| 1. Referral Code Bound (Top of Funnel) | `113,073` | `100.00%` | — |
| 2. Bound → First Referred Trade | `1,775 / 113,073` | **`1.57%`** | `[1.50%, 1.64%]` |
| 3. D7 Rolling Repeat (of Converted, Calibrated) | `1,052 / 1,709` | **`61.56%`** | `[59.23%, 63.83%]` |
| 4. D30 Retention (Days 8–30, Calibrated) | `716 / 1,436` | **`49.86%`** | `[47.28%, 52.44%]` |

## 2. Funnel Quality by Acquisition Source

| Acquisition Source | Bound Traders | Converted | Conv Rate | D7 Repeat | D30 Retained | 6M Volume ($M) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| External Affiliate / KOL | 1,931 | 1,438 | 74.47% | 64.1% | 50.5% | $6,827.22M |
| Official GMX Direct Code | 111,093 | 311 | 0.28% | 47.8% | 43.6% | $3,429.12M |
| Self-Bound Referral | 49 | 26 | 53.06% | 84.6% | 75.0% | $2,350.67M |

## 3. Trader Lifecycle Segmentation & Operational Playbook (as of `2026-11-30`)

| Lifecycle Stage | Traders | Trader Share | 6M Volume ($M) | Volume Share | Median Active Days | Recommended Ops Action |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `MATURE_CORE` | 412 | 14.0% | $6,191.33M | 68.8% | 51d | VIP fee-tier protection, dedicated BD support, early access to new perp markets |
| `GROWING` | 280 | 9.5% | $35.30M | 0.4% | 12d | Milestone volume rebate quest to graduate into MATURE_CORE |
| `NEW` | 187 | 6.4% | $106.30M | 1.2% | 1d | 7-day onboarding nudge & first-trade fee discount reminder |
| `DORMANT_AT_RISK` | 586 | 20.0% | $1,144.20M | 12.7% | 5d | Win-back trigger (15–45d inactivity): targeted fee-rebate voucher before full churn |
| `CHURNED` | 1,470 | 50.1% | $1,518.04M | 16.9% | 2d | Low-cost automated reactivation on major market volatility events |

![Funnel & Lifecycle](figures/fig02_funnel_lifecycle.png)
