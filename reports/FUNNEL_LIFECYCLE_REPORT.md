# Acquisition Funnel, Exact vs. Interval Retention & Lifecycle Report (`FUNNEL_LIFECYCLE_REPORT.md`)

> **Audit-Hardened Scope (P0-3)**:
> - Deduplicated to `112,985` unique bound addresses (`2026-06-01` to `2026-11-30`), separating `112,406` new-to-window addresses from `579` existing traders who bound a new code after prior trades in the window.
> - Uses **binding timestamp (`bind_ts`)** against hourly trade buckets: `1,217` bound addresses traded inside the **same hourly bucket** as their bind (`AMBIGUOUS_SAME_HOUR`). Both **Inclusive (`>= bind hour`)** and **Strict (`> bind hour`)** bounds are reported below.
> - Unverified / unmapped codes are explicitly classified as `UNKNOWN` rather than defaulted to External KOL.

## 1. End-to-End Funnel & Exact vs. Interval Retention (Explicit Valid Denominators)

| Metric | Numerator / Valid Denominator | Rate | Wilson 95% CI |
| --- | ---: | ---: | --- |
| Bind → Trade (All Binds, Inclusive `>= bind hour`) | `2,091 / 112,985` | **`1.85%`** | `[1.77%, 1.93%]` |
| Bind → Trade (All Binds, Strict `> bind hour`) | `1,951 / 112,985` | **`1.73%`** | `[1.65%, 1.80%]` |
| Fixed D7 Bind-to-Trade Conversion (`bind <= 2026-11-23`) | `1,544 / 112,805` | **`1.37%`** | `[1.30%, 1.44%]` |
| Fixed D30 Bind-to-Trade Conversion (`bind <= 2026-10-31`) | `1,485 / 111,911` | **`1.33%`** | `[1.26%, 1.40%]` |
| Exact Day +7 Retention (of Converted, `first_trade <= 11-23`) | `435 / 2,022` | **`21.51%`** | `[19.78%, 23.36%]` |
| Rolling D1–D7 Repeat Rate (of Converted, `first_trade <= 11-23`) | `1,267 / 2,022` | **`62.66%`** | `[60.53%, 64.74%]` |
| Exact Day +30 Retention (of Converted, `first_trade <= 10-31`) | `241 / 1,720` | **`14.01%`** | `[12.45%, 15.73%]` |
| Rolling D8–D30 Repeat Rate (of Converted, `first_trade <= 10-31`) | `928 / 1,720` | **`53.95%`** | `[51.59%, 56.30%]` |

## 2. Acquisition Source Breakdown & Same-Hour Ambiguity Sensitivity

| Acquisition Source | Bound (New / Pre-Exist) | Ambig Same-Hr | Conv Incl. (`>=Hr`) | Conv Strict (`>Hr`) | Fixed D7 Bind Conv | Exact D7 / Roll D1–7 | Exact D30 / Roll D8–30 | Post-Bind Vol ($M) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Official GMX Protocol Code` | `111,364` (`110,798` / `566`) | `13` | **`0.62%`** | **`0.62%`** | `0.20%` | `22.1%` / `60.4%` | `16.6%` / `62.4%` | `$4,156.04M` |
| `External Affiliate / KOL` | `1,588` (`1,580` / `8`) | `1,188` | **`86.21%`** | **`77.46%`** | `84.69%` | `20.6%` / `63.3%` | `12.4%` / `49.1%` | `$1,785.36M` |
| `Self-Bound Referral` | `33` (`28` / `5`) | `16` | **`81.82%`** | **`81.82%`** | `81.82%` | `51.9%` / `85.2%` | `24.0%` / `76.0%` | `$371.53M` |

> **Key Sensitivity Finding**: For `External Affiliate / KOL` (`n = 1,588`), inclusive bind-to-trade conversion is **`86.21%`** (`1,369/1,588`), while **strict post-bind-hour conversion** (excluding traders who only traded inside the ambiguous binding hour) drops to **`77.46%`** (`1,230/1,588`). Restricting strictly to new-to-window addresses (`n = 1,580`) yields **`77.34%`** strict conversion.

## 3. Trader Lifecycle Segmentation (as of `2026-11-30`)

| Lifecycle Stage | Traders | Trader Share | 6M Volume ($M) | Volume Share | Median Active Days |
| --- | ---: | ---: | ---: | ---: | ---: |
| `MATURE_CORE` | 412 | 14.0% | $6,191.33M | 68.8% | 51d |
| `GROWING` | 280 | 9.5% | $35.30M | 0.4% | 12d |
| `NEW` | 187 | 6.4% | $106.30M | 1.2% | 1d |
| `DORMANT_AT_RISK` | 586 | 20.0% | $1,144.20M | 12.7% | 5d |
| `CHURNED` | 1,470 | 50.1% | $1,518.04M | 16.9% | 2d |

![Funnel & Lifecycle](figures/fig02_funnel_lifecycle.png)
