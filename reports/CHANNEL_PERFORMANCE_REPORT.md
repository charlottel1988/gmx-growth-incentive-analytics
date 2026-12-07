# Channel & Affiliate Performance Report (`CHANNEL_PERFORMANCE_REPORT.md`)

> **Data Scope**: 100% census of GMX v2 Arbitrum referral trades over 6 complete UTC months (`2026-06-01` to `2026-11-30`). Zero synthetic data.

## 1. Executive KPIs

| KPI | Value | Business Interpretation |
| --- | ---: | --- |
| Active Affiliates (6M) | `374` | Unique affiliate addresses generating ≥1 referred trade |
| Effective Affiliates (≥$100K Vol) | `188` (`50.3%`) | Channels exceeding minimum commercial scale |
| Total Referred Volume | `$9.00B` | 6-month referred trading volume on GMX v2 Arbitrum |
| Total Affiliate Rebates Paid | `$244,970.20` (`0.27 bps`) | Direct commission paid to channel partners |
| Total Trader Discounts Paid | `$290,934.55` | Fee discount passed through to referred traders |
| Total Channel Cost (Rebate + Discount) | `$535,904.74` (`0.60 bps`) | Combined referral acquisition & retention subsidy |
| Top 1% Affiliate Volume Share | `70.31%` (`4` affiliates) | Extreme Pareto concentration (Top 10 = `84.5%`, Top 20 = `92.4%`) |

## 2. Channel Segmentation Breakdown

| Channel Segment | Affiliates | Active Referred Traders | 6M Volume ($M) | Volume Share | Rebates ($K) | Total Cost ($K) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `KEY_PARTNER_KOL` | 6 | 2,358 | $6,612.63M | 73.5% | $102.1K | $314.8K |
| `MID_AFFILIATE` | 94 | 132 | $1,565.06M | 17.4% | $86.0K | $105.3K |
| `SELF_REFERRAL_ONLY` | 46 | 46 | $445.42M | 5.0% | $30.2K | $83.1K |
| `GROWTH_AFFILIATE` | 8 | 239 | $357.99M | 4.0% | $26.2K | $32.0K |
| `LONG_TAIL` | 220 | 159 | $14.06M | 0.2% | $0.5K | $0.7K |

## 3. Monthly Trend (2026-06 to 2026-11)

| Month | Active Affiliates | Effective Affiliates (≥$100K) | Trades | Referred Volume ($M) | Rebates ($K) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-06 | 253 | 105 | 80,270 | $1,221.61M | $43.8K |
| 2026-07 | 171 | 73 | 56,290 | $2,151.09M | $57.7K |
| 2026-08 | 133 | 62 | 72,898 | $1,815.24M | $40.8K |
| 2026-09 | 125 | 58 | 69,177 | $1,166.09M | $27.8K |
| 2026-10 | 122 | 70 | 59,953 | $1,241.68M | $29.9K |
| 2026-11 | 131 | 72 | 72,818 | $1,399.45M | $45.0K |

## 4. Top 10 Channels (Anonymized Address Prefix)

| Rank | Affiliate | Tier | Segment | Active Traders | 6M Volume ($M) | Rebates ($K) | Rebate (bps) | Self-Ref Share |
| ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | `0x31e3...c3f2` | Tier 4 (Official Discount) | `KEY_PARTNER_KOL` | 455 | $2,231.24M | $0.0K | 0.00 | 0.0% |
| 2 | `0x2532...4e84` | Tier 0 (Standard) | `KEY_PARTNER_KOL` | 1,325 | $2,075.56M | $51.4K | 0.25 | 0.0% |
| 3 | `0xd426...d197` | Tier 3 (Official Discount) | `KEY_PARTNER_KOL` | 471 | $1,641.86M | $0.0K | 0.00 | 0.0% |
| 4 | `0xdea7...087c` | Tier 2 (VIP Partner) | `KEY_PARTNER_KOL` | 23 | $375.67M | $28.5K | 0.76 | 0.0% |
| 5 | `0xf487...6a62` | Tier 1 (Partner) | `MID_AFFILIATE` | 0 | $261.02M | $3.9K | 0.15 | 0.0% |
| 6 | `0x4087...a54d` | Tier 6 (Custom Partner) | `GROWTH_AFFILIATE` | 13 | $230.85M | $19.8K | 0.86 | 0.0% |
| 7 | `0x798f...ef10` | Tier 2 (VIP Partner) | `KEY_PARTNER_KOL` | 58 | $227.08M | $17.5K | 0.77 | 0.0% |
| 8 | `0xbcba...aae5` | Tier 6 (Custom Partner) | `MID_AFFILIATE` | 1 | $225.70M | $17.3K | 0.76 | 0.0% |
| 9 | `0xc192...0da4` | Tier 6 (Custom Partner) | `MID_AFFILIATE` | 2 | $192.00M | $15.0K | 0.78 | 0.0% |
| 10 | `0x4cd8...0f7f` | Tier 6 (Custom Partner) | `MID_AFFILIATE` | 1 | $140.13M | $8.6K | 0.61 | 0.0% |

> **Attribution Boundary Note**: On-chain `affiliateReferralTradeStatsByHours` records exact historical affiliate volume & rebates (`$8,995.16M` / `$244,970.20`, reconciling to `$0.00` with `traderReferralTradeStatsByHours`), whereas `traderReferrals` only exposes each trader's **latest** bound affiliate. Consequently, `165` affiliates (`4.8%` of volume, including Rank #5) show `0` *current* mapped traders because their historical traders later switched to another code (often GMX official discount codes). Similarly, `SELF_REFERRAL_ONLY` (`46` affiliates) counts affiliates whose sole mapped trader is themselves; an additional `13` self-referring addresses also referred external traders (total `59` exact self-referrals in `ANTI_SYBIL_LEAKAGE_REPORT.md`).

![Channel Quality](figures/fig01_channel_quality.png)
