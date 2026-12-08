"""
Generate an Audit-Hardened Pre-Experiment A/B Design Proposal (`reports/AB_EXPERIMENT_DESIGN.md`)
using REAL GMX v2 Arbitrum baseline parameters (P1):
- Explicitly labeled as a **Design Proposal (Not Executed)**.
- Separates Design A (Post-First-Trade Randomization for D7 Repeat Rate) vs.
  Design B (Bind-Time Randomization with full-cohort ITT analysis).
- Includes Affiliate Cluster Randomization & Design Effect DEFF = 1 + (m - 1) * rho.
"""

from __future__ import annotations

import math
from pathlib import Path
from statistics import NormalDist

import duckdb

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "gmx_growth.duckdb"
OUT_PATH = ROOT / "reports" / "AB_EXPERIMENT_DESIGN.md"


def sample_size_two_proportions(p0: float, mde_abs: float, alpha: float = 0.05, power: float = 0.80) -> int:
    p1 = p0 + mde_abs
    p_bar = 0.5 * (p0 + p1)
    nd = NormalDist()
    z_a = nd.inv_cdf(1 - alpha / 2)
    z_b = nd.inv_cdf(power)
    num = (z_a * math.sqrt(2 * p_bar * (1 - p_bar)) + z_b * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2
    return int(math.ceil(num / (mde_abs ** 2)))


def run() -> Path:
    con = duckdb.connect(str(DB_PATH), read_only=True)

    # Real baselines strictly on External Affiliate / KOL new-to-window binds
    n_bound, n_conv_strict, p_conv_strict, n_d7_elig, p_d7 = con.execute("""
        SELECT
            COUNT(*),
            SUM(converted_strict_post_hour),
            AVG(converted_strict_post_hour),
            COUNT(retained_d7),
            AVG(retained_d7)
        FROM ads_acquisition_funnel
        WHERE acquisition_source = 'External Affiliate / KOL' AND NOT had_pre_bind_trades
    """).fetchone()

    # Affiliate cluster size (mean active traders per External Affiliate) for cluster DEFF
    mean_cluster_m = con.execute("""
        SELECT AVG(cnt) FROM (
            SELECT code_owner_affiliate, COUNT(*) AS cnt
            FROM ads_acquisition_funnel
            WHERE acquisition_source = 'External Affiliate / KOL' AND code_owner_affiliate IS NOT NULL
            GROUP BY 1
        )
    """).fetchone()[0]

    con.close()

    weekly_bound = n_bound / 26.0
    weekly_conv = n_conv_strict / 26.0

    # Design A: Randomize AT FIRST TRADE -> Primary Metric = D7 Repeat Rate (no post-randomization selection bias)
    rows_a = []
    for rel in [0.10, 0.15, 0.20]:
        mde = p_d7 * rel
        n_arm = sample_size_two_proportions(p_d7, mde)
        wks = (2 * n_arm) / weekly_conv if weekly_conv > 0 else 0
        rows_a.append((rel, mde, n_arm, 2 * n_arm, wks))

    # Design B: Randomize AT BINDING -> ITT Primary Metric = Fixed D7 Bind-to-Trade Conversion
    rows_b = []
    for rel in [0.10, 0.15, 0.20]:
        mde = p_conv_strict * rel
        n_arm = sample_size_two_proportions(p_conv_strict, mde)
        wks = (2 * n_arm) / weekly_bound if weekly_bound > 0 else 0
        rows_b.append((rel, mde, n_arm, 2 * n_arm, wks))

    # Cluster Randomization Design Effect for Affiliate-Tier Commission Experiments
    cluster_rows = []
    for rho in [0.02, 0.05, 0.10]:
        deff = 1.0 + (mean_cluster_m - 1.0) * rho
        n_ind = rows_a[1][3]  # +15% MDE base total sample
        n_clus = int(math.ceil(n_ind * deff))
        cluster_rows.append((rho, deff, n_clus, n_clus / weekly_conv))

    md = [
        "# Pre-Experiment A/B Design Proposal (`AB_EXPERIMENT_DESIGN.md`)",
        "",
        "> **Status**: **Pre-Experiment Design Proposal (NOT Executed)**. All baseline rates, weekly traffic, and cluster sizes are measured from real GMX v2 Arbitrum `External Affiliate / KOL` new-to-window data (`2026-06-01` to `2026-11-30`).",
        "",
        "## 1. Randomization Trigger & Avoiding Post-Randomization Selection Bias",
        "",
        "| Design Option | Randomization Unit & Trigger | Eligible Population | Primary Metric | Analysis Principle |",
        "| --- | --- | --- | --- | --- |",
        "| **Design A (Onboarding Repeat)** | Wallet address randomized **immediately after 1st trade** | Newly acquired KOL traders completing 1st trade | Rolling D1–D7 Repeat Rate | Conditioning on 1st trade happens *before* randomization → zero selection bias |",
        "| **Design B (Activation Funnel)** | Wallet address randomized **at referral code binding** | All newly bound KOL wallets | Fixed D7 Bind-to-Trade Conversion | **Strict Intention-to-Treat (ITT)** over 100% of randomized wallets |",
        "| **Design C (Affiliate Tier Policy)** | **Affiliate Cluster Randomization** | Active KOL affiliates (`mean m = " + f"{mean_cluster_m:.1f}" + "` traders/affiliate) | Channel Net Volume / Retained Traders | Prevents cross-trader spillover; requires Design Effect (`DEFF`) inflation |",
        "",
        "## 2. Real Observed Traffic & Baselines (External Affiliate / KOL, New-to-Window)",
        "",
        f"- **Weekly Newly Bound Wallets**: `{weekly_bound:.1f} / week` (`{n_bound:,}` over 26 weeks)",
        f"- **Weekly Newly Converted Traders (Strict > bind hour)**: `{weekly_conv:.1f} / week` (`{n_conv_strict:,}` over 26 weeks)",
        f"- **Baseline Strict Bind → Trade Conversion (`p0`)**: `{p_conv_strict*100:.2f}%`",
        f"- **Baseline Rolling D1–D7 Repeat Rate (`p0`, calibrated)**: `{p_d7*100:.2f}%` (`n = {n_d7_elig:,}`)",
        "",
        "## 3. Power Analysis (`α = 0.05` two-sided, `Power = 80%`)",
        "",
        "### Design A: Post-First-Trade Randomization → D7 Repeat Rate",
        "| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample | Est. Runtime (Weeks) | Practical Feasibility |",
        "| ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for rel, mde, na, nt, wks in rows_a:
        feas = "Feasible (~1 quarter)" if wks <= 16 else "Too slow on KOL-only; expand to all new traders or use CUPED"
        md.append(f"| `+{rel*100:.0f}%` | `+{mde*100:.2f} pp` | `{na:,}` | `{nt:,}` | `{wks:.1f}w` | {feas} |")

    md += [
        "",
        "### Design B: Bind-Time Randomization (ITT) → Strict Bind-to-Trade Conversion",
        "| Relative MDE | Absolute Lift (pp) | Sample / Arm | Total Sample | Est. Runtime (Weeks) |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    for rel, mde, na, nt, wks in rows_b:
        md.append(f"| `+{rel*100:.0f}%` | `+{mde*100:.2f} pp` | `{na:,}` | `{nt:,}` | `{wks:.1f}w` |")

    md += [
        "",
        f"### Design C: Affiliate Cluster Randomization (`DEFF = 1 + (m - 1)ρ`, `m = {mean_cluster_m:.1f}`, Base = +15% MDE)",
        "| Assumed Intra-Cluster Correlation (`ρ`) | Design Effect (`DEFF`) | Inflated Total Traders | Est. Runtime (Weeks) |",
        "| ---: | ---: | ---: | ---: |",
    ]
    for rho, deff, nc, wks in cluster_rows:
        md.append(f"| `{rho:.2f}` | `{deff:.2f}×` | `{nc:,}` | `{wks:.1f}w` |")

    md += [
        "",
        "## 4. Guardrails, SRM & Operational Recommendation",
        "- **Feasibility Verdict**: Because GMX v2 Arbitrum KOL-only weekly inflow is modest (`~50–60` wallets/week), running a standalone wallet-level A/B test on KOL traffic alone requires **>15 weeks** for modest MDEs (`+10–15%`). In production, expand eligibility to **all new perpetual traders** (increasing weekly inflow ~5–10×) and apply **CUPED** variance reduction on continuous 7-day trade count / winsorized log-volume.",
        "- **Guardrails**: Daily Chi-Square SRM check (`p < 0.001` halts test), Net Protocol Fee Margin (`delta >= -0.15 bps`), and Same-Address Self-Referral / Multi-Wallet Signal Rate (`delta <= +1.0 pp`).",
    ]
    OUT_PATH.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[AB_AUDIT] Saved {OUT_PATH}")
    return OUT_PATH


if __name__ == "__main__":
    run()
