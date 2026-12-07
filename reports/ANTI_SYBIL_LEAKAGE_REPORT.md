# Anti-Sybil, Self-Referral & Rebate Leakage Report (`ANTI_SYBIL_LEAKAGE_REPORT.md`)

> **Honest Methodology Note**: On-chain addresses do not carry KYC labels. Therefore, we strictly separate **Deterministic Exact Self-Referrals** (`trader == affiliate`, 100% certain) from **Behavioral Risk Flags** (1-to-1 dedicated whale proxies, captive affiliates, and single-hour burst wash patterns) that require ops/risk review before clawback.

## 1. Executive Leakage Summary (2026-06 to 2026-11)

| Risk Category | Traders | Trader Share | 6M Volume ($M) | Rebates ($K) | Discounts ($K) | Total Payout ($K) | Payout Share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `CLEAN_ORGANIC` | 2,825 | 96.25% | $6,737.46M | $131.9K | $221.0K | $352.9K | **65.84%** |
| `SELF_REFERRAL_EXACT` | 59 | 2.01% | $1,650.76M | $77.4K | $56.5K | $134.0K | **25.00%** |
| `DEDICATED_1TO1_PROXY_WHALE` | 35 | 1.19% | $468.81M | $29.5K | $10.3K | $39.8K | **7.42%** |
| `CAPTIVE_AFFILIATE_CONCENTRATED` | 9 | 0.31% | $36.95M | $4.7K | $0.2K | $4.9K | **0.91%** |
| `BURST_WASH_SUSPECT` | 7 | 0.24% | $101.17M | $1.5K | $2.9K | $4.4K | **0.82%** |

## 2. Key Risk Findings & Rule Recommendations

- **Exact Self-Referral (`trader == affiliate`)**: `59` addresses (`2.01%` of referred traders) generated `$1,650.76M` in volume and captured **`$133,985.77`** (`25.00%` of all referral subsidies). Blocking `trader == affiliate` at the smart-contract or settlement layer is zero-false-positive and immediately recovers this leakage.
- **Combined Suspect Leakage (Exact + 1-to-1 Dedicated Proxy + Captive + Burst)**: `110` addresses (`3.75%` of traders) accounted for **`$183,046.32`** (**`34.16%`** of total referral payouts).
- **Actionable Exchange Risk Controls**:
  1. **Hard Rule (Zero FP)**: Disable affiliate rebate payouts when `trader_address == affiliate_address`.
  2. **Tier-2/3 Minimum Diversity Gate**: Require `>= 5` independent funded traders with max single-trader volume share `<= 70%` to qualify for Partner Tier rebates (neutralizes 1-to-1 captive proxy wallets).
  3. **Delayed Rebate Settlement + Funding-Graph Check**: Hold affiliate payouts >`$5,000/week` for 48h T+2 review to flag same-funder clusters.

## 3. Top 10 Highest-Leakage Flagged Cases (Anonymized)

| Rank | Trader | Risk Flag | Code | Active Days | Volume ($M) | Total Payout ($K) |
| ---: | --- | --- | --- | ---: | ---: | ---: |
| 1 | `0x1064...67a6` | `SELF_REFERRAL_EXACT` | `Tarantel0815` | 171 | $703.55M | $66.16K |
| 2 | `0x288c...f22f` | `DEDICATED_1TO1_PROXY_WHALE` | `wagor` | 91 | $225.70M | $18.59K |
| 3 | `0x1640...1a4c` | `DEDICATED_1TO1_PROXY_WHALE` | `909` | 39 | $141.03M | $14.06K |
| 4 | `0xe375...4133` | `SELF_REFERRAL_EXACT` | `1234567890qwe` | 152 | $215.06M | $12.52K |
| 5 | `0x298c...abb7` | `SELF_REFERRAL_EXACT` | `GMXBalancer` | 183 | $129.45M | $12.44K |
| 6 | `0xd852...9694` | `SELF_REFERRAL_EXACT` | `Ahcai888` | 10 | $100.48M | $9.55K |
| 7 | `0x565a...ccb2` | `SELF_REFERRAL_EXACT` | `GDVD` | 62 | $127.28M | $6.88K |
| 8 | `0x0bd2...5e8d` | `SELF_REFERRAL_EXACT` | `last1` | 163 | $78.89M | $5.71K |
| 9 | `0xacee...b330` | `SELF_REFERRAL_EXACT` | `ATL` | 41 | $60.97M | $4.68K |
| 10 | `0x81d6...02ac` | `DEDICATED_1TO1_PROXY_WHALE` | `godrun` | 14 | $29.30M | $3.04K |

![Anti-Sybil Leakage](figures/fig04_anti_sybil_leakage.png)
