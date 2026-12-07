# Acquisition Funnel, Retention & Lifecycle Report (`FUNNEL_LIFECYCLE_REPORT.md`)

> **Scope**: 100% census of GMX v2 Arbitrum first-time referral bindings (`2026-06-01` to `2026-11-30`) matched against real referral trade activity. Denominators for D7 (`first_trade <= 2026-11-23`) and D30 (`first_trade <= 2026-10-31`) are strictly right-censoring calibrated.

## 1. End-to-End Referral Acquisition Funnel

| Funnel Step | Numerator / Denominator | Rate | Wilson 95% CI |
| --- | ---: | ---: | --- |
| 1. Referral Code Bound (Top of Funnel) | `112,985` | `100.00%` | — |
| 2. Bound → First Referred Trade | `2,094 / 112,985` | **`1.85%`** | `[1.78%, 1.93%]` |
| 3. D7 Rolling Repeat (of Converted, Calibrated) | `1,265 / 2,025` | **`62.47%`** | `[60.34%, 64.55%]` |
| 4. D30 Retention (Days 8–30, Calibrated) | `929 / 1,723` | **`53.92%`** | `[51.56%, 56.26%]` |

## 2. Funnel Quality by Acquisition Source

| Acquisition Source | Bound Traders | Converted | Conv Rate | D7 Repeat | D30 Retained | 6M Volume ($M) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| External Affiliate / KOL | 1,588 | 1,369 | 86.21% | 63.3% | 49.1% | $1,792.31M |
| Official GMX Protocol Code | 111,364 | 698 | 0.63% | 59.9% | 62.2% | $4,181.98M |
| Self-Bound Referral | 33 | 27 | 81.82% | 85.2% | 76.0% | $372.47M |

## 3. Trader Lifecycle Segmentation & Operational Playbook (as of `2026-11-30`)

| Lifecycle Stage | Traders | Trader Share | 6M Volume ($M) | Volume Share | Median Active Days | Recommended Ops Action |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `MATURE_CORE` | 412 | 14.0% | $6,191.33M | 68.8% | 51d | VIP fee-tier protection, dedicated BD support, early access to new perp markets |
| `GROWING` | 280 | 9.5% | $35.30M | 0.4% | 12d | Milestone volume rebate quest to graduate into MATURE_CORE |
| `NEW` | 187 | 6.4% | $106.30M | 1.2% | 1d | 7-day onboarding nudge & first-trade fee discount reminder |
| `DORMANT_AT_RISK` | 586 | 20.0% | $1,144.20M | 12.7% | 5d | Win-back trigger (15–45d inactivity): targeted fee-rebate voucher before full churn |
| `CHURNED` | 1,470 | 50.1% | $1,518.04M | 16.9% | 2d | Low-cost automated reactivation on major market volatility events |

![Funnel & Lifecycle](figures/fig02_funnel_lifecycle.png)
