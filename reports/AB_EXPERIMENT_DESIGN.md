# Pre-Experiment A/B Design Proposal (`AB_EXPERIMENT_DESIGN.md`)

> **Status**: **Pre-Experiment Design Proposal (NOT Executed)**. All baseline rates, weekly traffic, and cluster sizes are measured from real GMX v2 Arbitrum `External Affiliate / KOL` new-to-window data (`2026-06-01` to `2026-11-30`).

## 1. Randomization Trigger & Avoiding Post-Randomization Selection Bias

| Design Option | Randomization Unit & Trigger | Eligible Population | Primary Metric | Analysis Principle |
| --- | --- | --- | --- | --- |
| **Design A (Onboarding Repeat)** | Wallet address randomized **immediately after 1st trade** | Newly acquired KOL traders completing 1st trade | Rolling D1–D7 Repeat Rate | Conditioning on 1st trade happens *before* randomization → zero selection bias |
| **Design B (Activation Funnel)** | Wallet address randomized **at referral code binding** | All newly bound KOL wallets | Fixed D7 Bind-to-Trade Conversion | **Strict Intention-to-Treat (ITT)** over 100% of randomized wallets |
| **Design C (Affiliate Tier Policy)** | **Affiliate Cluster Randomization** | Active KOL affiliates (`mean m = 10.8` traders/affiliate) | Channel Net Volume / Retained Traders | Prevents cross-trader spillover; requires Design Effect (`DEFF`) inflation |

## 2. Real Observed Traffic & Baselines (External Affiliate / KOL, New-to-Window)

- **Weekly Newly Bound Wallets**: `60.8 / week` (`1,580` over 26 weeks)
- **Weekly Newly Converted Traders (Strict > bind hour)**: `47.0 / week` (`1,222` over 26 weeks)
- **Baseline Strict Bind → Trade Conversion (`p0`)**: `77.34%`
- **Baseline Rolling D1–D7 Repeat Rate (`p0`, calibrated)**: `63.20%` (`n = 1,307`)

## 3. Power Analysis (`α = 0.05` two-sided, `Power = 80%`)

### Design A: Post-First-Trade Randomization → D7 Repeat Rate
| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample | Est. Runtime (Weeks) | Practical Feasibility |
| ---: | ---: | ---: | ---: | ---: | --- |
| `+10%` | `+6.32 pp` | `877` | `1,754` | `37.3w` | Too slow on KOL-only; expand to all new traders or use CUPED |
| `+15%` | `+9.48 pp` | `380` | `760` | `16.2w` | Too slow on KOL-only; expand to all new traders or use CUPED |
| `+20%` | `+12.64 pp` | `208` | `416` | `8.9w` | Feasible (~1 quarter) |

### Design B: Bind-Time Randomization (ITT) → Strict Bind-to-Trade Conversion
| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample | Est. Runtime (Weeks) |
| ---: | ---: | ---: | ---: | ---: |
| `+10%` | `+7.73 pp` | `400` | `800` | `13.2w` |
| `+15%` | `+11.60 pp` | `163` | `326` | `5.4w` |
| `+20%` | `+15.47 pp` | `83` | `166` | `2.7w` |

### Design C: Affiliate Cluster Randomization (`DEFF = 1 + (m - 1)ρ`, `m = 10.8`, Base = +15% MDE)
| Assumed Intra-Cluster Correlation (`ρ`) | Design Effect (`DEFF`) | Inflated Total Traders | Est. Runtime (Weeks) |
| ---: | ---: | ---: | ---: |
| `0.02` | `1.20×` | `910` | `19.4w` |
| `0.05` | `1.49×` | `1,133` | `24.1w` |
| `0.10` | `1.98×` | `1,506` | `32.0w` |

## 4. Guardrails, SRM & Operational Recommendation
- **Feasibility Verdict**: Because GMX v2 Arbitrum KOL-only weekly inflow is modest (`~50–60` wallets/week), running a standalone wallet-level A/B test on KOL traffic alone requires **>15 weeks** for modest MDEs (`+10–15%`). In production, expand eligibility to **all new perpetual traders** (increasing weekly inflow ~5–10×) and apply **CUPED** variance reduction on continuous 7-day trade count / winsorized log-volume.
- **Guardrails**: Daily Chi-Square SRM check (`p < 0.001` halts test), Net Protocol Fee Margin (`delta >= -0.15 bps`), and Same-Address Self-Referral / Multi-Wallet Signal Rate (`delta <= +1.0 pp`).
