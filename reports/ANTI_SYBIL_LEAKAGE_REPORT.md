# Self-Referral & Referral Risk-Signal Audit (`ANTI_SYBIL_LEAKAGE_REPORT.md`)

> **Strict Methodological & Legal Boundary (P0-6)**:
> - On-chain addresses lack KYC / ground-truth fraud labels; **no precision, recall, or confirmed fraud loss is fabricated here**.
> - `SELF_REFERRAL_SAME_ADDRESS` (`trader == affiliate`) is deterministic on-chain, **but GMX v2 smart contracts do not prohibit self-referral on-chain**. It is reported as a **subsidy efficiency / policy design finding**, not an accusation of rule violation.
> - All `MANUAL_REVIEW_*` categories are **behavioral screening signals** pending human ops review (e.g., an institutional desk or VIP trader may legitimately use a dedicated sub-account/code). Unflagged addresses are labeled `NO_RULE_HIT` (not proven organic).

## 1. Risk-Associated Payout Breakdown (2026-06 to 2026-11)

| Signal Category | Evidence Level | Traders | 6M Volume ($M) | Rebates ($K) | Discounts ($K) | Associated Payout ($K) | Share |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `NO_RULE_HIT` | Unflagged | 2,825 | $6,737.46M | $131.9K | $221.0K | $352.9K | **65.84%** |
| `SELF_REFERRAL_SAME_ADDRESS` | Deterministic address match (policy review) | 59 | $1,650.76M | $77.4K | $56.5K | $134.0K | **25.00%** |
| `MANUAL_REVIEW_1TO1_PROXY` | Heuristic signal (manual review) | 35 | $468.81M | $29.5K | $10.3K | $39.8K | **7.42%** |
| `MANUAL_REVIEW_CAPTIVE_AFFILIATE` | Heuristic signal (manual review) | 9 | $36.95M | $4.7K | $0.2K | $4.9K | **0.91%** |
| `MANUAL_REVIEW_BURST_VOLUME` | Heuristic signal (manual review) | 7 | $101.17M | $1.5K | $2.9K | $4.4K | **0.82%** |

## 2. Accounting Distinction: Associated Payout vs. Confirmed Loss vs. Policy-Recoverable

- **Risk-Associated Subsidy Payout (All Flagged Signals)**: `$183,046.32` (`34.16%` of `$535,905.52` across `110` addresses).
- **Same-Address Self-Referral Associated Payout**: `$133,985.77` (`25.00%`, of which affiliate rebate portion = `$77,439.00`).
- **Confirmed Fraud / Policy-Violation Loss**: **N/A (0% confirmed without protocol policy enforcement & manual KYC/funding-graph audit)**.
- **Upper-Bound Policy-Recoverable (if protocol adopts a prospective `trader != affiliate` rebate rule)**: Up to `$77,439.00` in affiliate rebates over a comparable 6-month window (subject to behavioral adaptation such as multi-wallet splitting).

## 3. Heuristic Threshold Sensitivity (`MANUAL_REVIEW_1TO1_PROXY`)

| Volume Threshold | Flagged Traders | Associated Payout ($K) | Share of Total Payout |
| ---: | ---: | ---: | ---: |
| `>= $50,000` | `41` | `$39.8K` | `7.43%` |
| `>= $100,000` | `35` | `$39.8K` | `7.42%` |
| `>= $500,000` | `25` | `$39.7K` | `7.40%` |

## 4. Anonymized Manual-Review Queue Sample (Top 10 by Associated Payout)

| Rank | Trader (Masked) | Signal | Code | Active Days | Affiliate Unique Traders | Volume ($M) | Associated Payout ($K) |
| ---: | --- | --- | --- | ---: | ---: | ---: | ---: |
| 1 | `0x1064...67a6` | `SELF_REFERRAL_SAME_ADDRESS` | `Tarantel0815` | 171 | 1 | $703.55M | $66.16K |
| 2 | `0x288c...f22f` | `MANUAL_REVIEW_1TO1_PROXY` | `wagor` | 91 | 1 | $225.70M | $18.59K |
| 3 | `0x1640...1a4c` | `MANUAL_REVIEW_1TO1_PROXY` | `909` | 39 | 1 | $141.03M | $14.06K |
| 4 | `0xe375...4133` | `SELF_REFERRAL_SAME_ADDRESS` | `1234567890qwe` | 152 | 1 | $215.06M | $12.52K |
| 5 | `0x298c...abb7` | `SELF_REFERRAL_SAME_ADDRESS` | `GMXBalancer` | 183 | 2 | $129.45M | $12.44K |
| 6 | `0xd852...9694` | `SELF_REFERRAL_SAME_ADDRESS` | `Ahcai888` | 10 | 1 | $100.48M | $9.55K |
| 7 | `0x565a...ccb2` | `SELF_REFERRAL_SAME_ADDRESS` | `GDVD` | 62 | 1 | $127.28M | $6.88K |
| 8 | `0x0bd2...5e8d` | `SELF_REFERRAL_SAME_ADDRESS` | `last1` | 163 | 1 | $78.89M | $5.71K |
| 9 | `0xacee...b330` | `SELF_REFERRAL_SAME_ADDRESS` | `ATL` | 41 | 2 | $60.97M | $4.68K |
| 10 | `0x81d6...02ac` | `MANUAL_REVIEW_1TO1_PROXY` | `godrun` | 14 | 1 | $29.30M | $3.04K |

![Risk Signal Audit](figures/fig04_anti_sybil_leakage.png)
