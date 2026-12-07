# Incentive Program Causal Evaluation & ROI Report (`INCENTIVE_DID_ROI_REPORT.md`)

> **Natural Experiment Design**: Compares **GMX v2 Arbitrum** (treated with 12M ARB Arbitrum STIP grant starting `2023-11-08` and Summer 2024 STIP-Bridge/LTIPP) against **GMX v2 Avalanche** (identical protocol mechanics & UI, **0 ARB** incentives) on 100% real daily on-chain volume and fee data (`2023-08-01` to `2024-12-31`), valued using real Binance `ARBUSDT` daily closing prices.

## 1. Parallel-Trends Pre-Test (`2023-08-01` to `2023-11-07`)

| Outcome (`log1p`) | Pre-Period Differential Trend (`t × treat`) | HAC p-value | Parallel Trends Plausible? |
| --- | ---: | ---: | --- |
| Daily Volume (`total_volume_usd`) | `-0.00319` | `0.8171` | Yes (p > 0.05) |
| Daily Protocol Fees (`total_fee_usd`) | `-0.00224` | `0.8653` | Yes (p > 0.05) |

## 2. Difference-in-Differences Causal Lift & Post-Incentive Decay

### A. Daily Trading Volume DiD (`log1p(total_volume_usd)`, Newey-West HAC SEs)

| Regime | DiD Coef (`β`) | HAC SE | p-value | Causal Lift % (95% CI) | Actual Arb Vol ($B) | DiD Incremental Vol ($B) |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| `STIP_ACTIVE` | `+0.6916` | `0.4020` | `0.0854` | **`+99.7%`** (`[-9.2%, +339.1%]`) | $29.65B | $+14.80B |
| `POST_STIP_COOLDOWN` | `+0.2522` | `0.3969` | `0.5251` | **`+28.7%`** (`[-40.9%, +180.1%]`) | $10.42B | $+2.32B |
| `LTIPP_STIP_BRIDGE` | `-0.2420` | `0.3988` | `0.5440` | **`-21.5%`** (`[-64.1%, +71.5%]`) | $14.29B | $-3.91B |
| `POST_INCENTIVE_ORGANIC` | `-0.3639` | `0.4185` | `0.3845` | **`-30.5%`** (`[-69.4%, +57.8%]`) | $23.91B | $-10.50B |

### B. Daily Protocol Fees DiD (`log1p(total_fee_usd)`, Newey-West HAC SEs)

| Regime | DiD Coef (`β`) | HAC SE | p-value | Causal Lift % (95% CI) | Actual Arb Fees ($M) | DiD Incremental Fees ($M) |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| `STIP_ACTIVE` | `+0.6047` | `0.4084` | `0.1386` | **`+83.1%`** (`[-17.8%, +307.6%]`) | $24.31M | $+11.03M |
| `POST_STIP_COOLDOWN` | `-0.0327` | `0.4053` | `0.9357` | **`-3.2%`** (`[-56.3%, +114.2%]`) | $10.90M | $-0.36M |
| `LTIPP_STIP_BRIDGE` | `-0.1385` | `0.4105` | `0.7358` | **`-12.9%`** (`[-61.0%, +94.6%]`) | $11.87M | $-1.76M |
| `POST_INCENTIVE_ORGANIC` | `-0.1957` | `0.4408` | `0.6571` | **`-17.8%`** (`[-65.3%, +95.1%]`) | $24.31M | $-5.25M |

## 3. STIP Incentive Unit Economics & ROI (`2023-11-08` to `2024-03-29`)

- **Real Average `ARBUSDT` Close Price (STIP window)**: `$1.6156` (Binance public daily klines)
- **STIP Total Grant Cost (12M ARB)**: `$19.39M` | **Direct Trading + LP Allocation (10M ARB)**: `$16.16M`
- **DiD Incremental Trading Volume**: `$14.80B` → **`$916.4` incremental volume per $1 direct ARB subsidy**
- **DiD Incremental Protocol Fees**: `$11.03M` → **Direct Fee ROI = `68.3%`** (Total Grant Fee ROI = `56.9%`)

> **Business Takeaway**: Like most Web3 token-subsidy campaigns, direct fee ROI during the subsidy window alone is typically `< 100%` unless the incentive permanently shifts the organic post-incentive baseline (sticky TVL & trader habit). Comparing `STIP_ACTIVE` vs. `POST_STIP_COOLDOWN` and `POST_INCENTIVE_ORGANIC` above directly quantifies how much lift survived after ARB emissions stopped.

![Incentive DiD & ROI](figures/fig03_incentive_did_roi.png)
