# Incentive Program Causal Evaluation & Budget Recovery Report (`INCENTIVE_DID_ROI_REPORT.md`)

> **Methodology & Identification Caveats (P0-4 & P0-5)**:
> - Constructs **date-paired cross-chain difference series** `Δy_t = log1p(Y_arb,t) - log1p(Y_avax,t)` (and level difference `ΔY_t = Y_arb,t - Y_avax,t`) on 100% real daily GMX v2 data, with **Newey-West HAC SEs** (primary `lag=14`, sensitivity `7/14/28`).
> - **Important Causal Limit**: Because only **1 treated chain (Arbitrum)** and **1 control chain (Avalanche)** exist, standard errors reflect time-series autocorrelation rather than cross-sectional cluster uncertainty. Chain-specific shocks (e.g., Arbitrum ecosystem airdrop/DeFi booms, concurrent non-GMX incentives, or Avalanche liquidity shifts) cannot be fully separated. Failing to reject parallel pre-trends (`p > 0.05`) is a **necessary diagnostic, NOT proof of causal identification**.

## 1. Pre-Trend Diagnostic & In-Time Placebo Test (`2023-08-15` to `2023-11-07`, HAC lag=14)

| Paired Log-Diff Outcome | Pre-Trend Slope (`95% CI`) | Pre-Trend p-val | In-Time Placebo (`2023-09-25`) β (SE) | Placebo p-val |
| --- | --- | ---: | --- | ---: |
| Volume (`Δlog1p`) | `+0.00140` (`[-0.00548, +0.00829]`) | `0.6897` | `+0.1733` (`0.2150`) | `0.4203` |
| Protocol Fees (`Δlog1p`) | `+0.00137` (`[-0.00380, +0.00654]`) | `0.6036` | `+0.1864` (`0.1704`) | `0.2740` |

## 2. Paired-Difference DiD Results (Log & Level Specifications, HAC lag=14)

### A. Daily Volume (`total_volume_usd`)

| Regime | Log DiD β (HAC SE) | p-val | Implied % Lift (95% CI) | Level DiD ($M/day, p-val) | Incremental Vol $B (95% CI) |
| --- | --- | ---: | --- | --- | --- |
| `STIP_ACTIVE` | `+0.7706` (`0.1310`) | `0.0000` | **`+116.1%`** (`[+67.2%, +179.4%]`) | `$+168.6M` (`p=0.0000`) | `$+15.93B` (`[$+11.92B, $+19.04B]`) |
| `POST_STIP_COOLDOWN` | `+0.3312` (`0.1406`) | `0.0185` | **`+39.3%`** (`[+5.7%, +83.5%]`) | `$+94.1M` (`p=0.0000`) | `$+2.94B` (`[$+0.56B, $+4.74B]`) |
| `LTIPP_STIP_BRIDGE` | `-0.1630` (`0.1460`) | `0.2644` | **`-15.0%`** (`[-36.2%, +13.1%]`) | `$+112.2M` (`p=0.0000`) | `$-2.53B` (`[$-8.10B, $+1.66B]`) |
| `POST_INCENTIVE_ORGANIC` | `-0.2849` (`0.1371`) | `0.0377` | **`-24.8%`** (`[-42.5%, -1.6%]`) | `$+173.3M` (`p=0.0000`) | `$-7.88B` (`[$-17.68B, $-0.39B]`) |

### B. Daily Protocol Fees (`total_fee_usd`)

| Regime | Log DiD β (HAC SE) | p-val | Implied % Lift (95% CI) | Level DiD ($K/day, p-val) | Incremental Fees $M (95% CI) |
| --- | --- | ---: | --- | --- | --- |
| `STIP_ACTIVE` | `+0.6662` (`0.1007`) | `0.0000` | **`+94.7%`** (`[+59.8%, +137.2%]`) | `$+141.0K` (`p=0.0000`) | `$+11.82M` (`[$+9.10M, $+14.06M]`) |
| `POST_STIP_COOLDOWN` | `+0.0288` (`0.1504`) | `0.8484` | **`+2.9%`** (`[-23.4%, +38.2%]`) | `$+105.1K` (`p=0.0000`) | `$+0.31M` (`[$-3.32M, $+3.01M]`) |
| `LTIPP_STIP_BRIDGE` | `-0.0770` (`0.1475`) | `0.6014` | **`-7.4%`** (`[-30.7%, +23.6%]`) | `$+97.6K` (`p=0.0000`) | `$-0.95M` (`[$-5.25M, $+2.27M]`) |
| `POST_INCENTIVE_ORGANIC` | `-0.1342` (`0.1313`) | `0.3067` | **`-12.6%`** (`[-32.4%, +13.1%]`) | `$+187.4K` (`p=0.0000`) | `$-3.49M` (`[$-11.65M, $+2.82M]`) |

## 3. Robustness Checks: HAC Lag (`7/14/28d`) & Pre-Period Baseline Sensitivity (`STIP_ACTIVE`)

| Sensitivity Dimension | Setting | Volume β (SE, p-val) | Fee β (SE, p-val) |
| --- | --- | --- | --- |
| HAC Max Lags | `7d` | `+0.7706` (`0.1313`, `p=0.0000`) | `+0.6662` (`0.1041`, `p=0.0000`) |
| HAC Max Lags | `14d` | `+0.7706` (`0.1310`, `p=0.0000`) | `+0.6662` (`0.1007`, `p=0.0000`) |
| HAC Max Lags | `28d` | `+0.7706` (`0.1038`, `p=0.0000`) | `+0.6662` (`0.0839`, `p=0.0000`) |
| Pre-Period Start | `2023-08-01` | `+0.6916` (`0.1453`, `p=0.0000`) | `+0.6047` (`0.1158`, `p=0.0000`) |
| Pre-Period Start | `2023-08-15` | `+0.7706` (`0.1310`, `p=0.0000`) | `+0.6662` (`0.1007`, `p=0.0000`) |
| Pre-Period Start | `2023-09-01` | `+0.7915` (`0.1489`, `p=0.0000`) | `+0.6850` (`0.1135`, `p=0.0000`) |

## 4. STIP Budget Cost Recovery Scenarios (Not Net ROI)

> **Cost Valuation Note**: Because transaction-level ARB disbursement & clawback ledgers are not ingested here, costs are valued under **public budget allocation scenarios** using the real STIP-window average Binance `ARBUSDT` daily close (`$1.6156`). Under GMX v2's public fee split (63% GM LPs / 27% GMX Stakers / 10% Protocol Treasury), **Gross Fee Recovery** includes LP fees and is **NOT protocol net ROI**; **Protocol+Staker Recovery (37%)** reflects fees retained outside LPs.

| Budget Scenario | Budget Cost ($M) | Incremental Vol / $1 | Gross Fee Recovery % (95% CI) | Protocol+Staker (37%) Recovery % |
| --- | ---: | ---: | --- | ---: |
| Conservative Direct (8M ARB) | `$12.92M` | `$1,232.8` | **`91.5%`** (`[70.4%, 108.8%]`) | `33.8%` |
| Mid Direct Trading+LP (10M ARB) | `$16.16M` | `$986.2` | **`73.2%`** (`[56.3%, 87.0%]`) | `27.1%` |
| Full STIP Grant Budget (12M ARB) | `$19.39M` | `$821.8` | **`61.0%`** (`[46.9%, 72.5%]`) | `22.6%` |

![Incentive DiD & Event Study](figures/fig03_incentive_did_roi.png)
