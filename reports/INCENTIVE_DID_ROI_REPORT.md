# Incentive Program Causal Evaluation & ROI Report (`INCENTIVE_DID_ROI_REPORT.md`)

> **Natural Experiment Design**: Compares **GMX v2 Arbitrum** (treated with 12M ARB Arbitrum STIP grant starting `2023-11-08` and Summer 2024 STIP-Bridge/LTIPP) against **GMX v2 Avalanche** (identical protocol mechanics & UI, **0 ARB** incentives) on 100% real daily on-chain volume and fee data (`2023-08-15` to `2024-12-31`, excluding the Aug 1–14 initial launch ramp where min daily volume was `$2.2K`), valued using real Binance `ARBUSDT` daily closing prices.

## 1. Parallel-Trends Pre-Test (`2023-08-15` to `2023-11-07`, 85 Pre-Treatment Days)

| Outcome (`log1p`) | Pre-Period Differential Trend (`t × treat`) | HAC p-value | Parallel Trends Plausible? |
| --- | ---: | ---: | --- |
| Daily Volume (`total_volume_usd`) | `+0.00140` | `0.7899` | Yes (p > 0.05) |
| Daily Protocol Fees (`total_fee_usd`) | `+0.00137` | `0.7776` | Yes (p > 0.05) |

## 2. Difference-in-Differences Causal Lift & Post-Incentive Decay

### A. Daily Trading Volume DiD (`log1p(total_volume_usd)`, Newey-West HAC SEs)

| Regime | DiD Coef (`β`) | HAC SE | p-value | Causal Lift % (95% CI) | Actual Arb Vol ($B) | DiD Incremental Vol ($B) |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| `STIP_ACTIVE` | `+0.7706` | `0.2570` | `0.0027` | **`+116.1%`** (`[+30.6%, +257.7%]`) | $29.65B | $+15.93B |
| `POST_STIP_COOLDOWN` | `+0.3312` | `0.2562` | `0.1961` | **`+39.3%`** (`[-15.7%, +130.1%]`) | $10.42B | $+2.94B |
| `LTIPP_STIP_BRIDGE` | `-0.1630` | `0.2399` | `0.4970` | **`-15.0%`** (`[-46.9%, +36.0%]`) | $14.29B | $-2.53B |
| `POST_INCENTIVE_ORGANIC` | `-0.2849` | `0.2871` | `0.3210` | **`-24.8%`** (`[-57.2%, +32.0%]`) | $23.91B | $-7.88B |

### B. Daily Protocol Fees DiD (`log1p(total_fee_usd)`, Newey-West HAC SEs)

| Regime | DiD Coef (`β`) | HAC SE | p-value | Causal Lift % (95% CI) | Actual Arb Fees ($M) | DiD Incremental Fees ($M) |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| `STIP_ACTIVE` | `+0.6662` | `0.2656` | `0.0121` | **`+94.7%`** (`[+15.7%, +227.6%]`) | $24.31M | $+11.82M |
| `POST_STIP_COOLDOWN` | `+0.0288` | `0.2682` | `0.9146` | **`+2.9%`** (`[-39.2%, +74.1%]`) | $10.90M | $+0.31M |
| `LTIPP_STIP_BRIDGE` | `-0.0770` | `0.2558` | `0.7633` | **`-7.4%`** (`[-43.9%, +52.9%]`) | $11.87M | $-0.95M |
| `POST_INCENTIVE_ORGANIC` | `-0.1342` | `0.3147` | `0.6698` | **`-12.6%`** (`[-52.8%, +62.0%]`) | $24.31M | $-3.49M |

## 3. STIP Incentive Unit Economics & ROI (`2023-11-08` to `2024-03-29`)

- **Real Average `ARBUSDT` Close Price (STIP window)**: `$1.6156` (Binance public daily klines)
- **STIP Total Grant Cost (12M ARB)**: `$19.39M` | **Direct Trading + LP Allocation (10M ARB)**: `$16.16M`
- **DiD Incremental Trading Volume**: `$15.93B` → **`$986.2` incremental volume per $1 direct ARB subsidy**
- **DiD Incremental Protocol Fees**: `$11.82M` → **Direct Fee ROI = `73.2%`** (Total Grant Fee ROI = `61.0%`)

> **Business Takeaway**: Like most Web3 token-subsidy campaigns, direct fee ROI during the subsidy window alone is typically `< 100%` unless the incentive permanently shifts the organic post-incentive baseline (sticky TVL & trader habit). Comparing `STIP_ACTIVE` vs. `POST_STIP_COOLDOWN` and `POST_INCENTIVE_ORGANIC` above directly quantifies how much lift survived after ARB emissions stopped.

![Incentive DiD & ROI](figures/fig03_incentive_did_roi.png)
