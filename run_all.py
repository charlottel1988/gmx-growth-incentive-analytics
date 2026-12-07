"""Run the complete GMX v2 Growth & Incentive Analytics pipeline end-to-end."""

from __future__ import annotations

import json
from pathlib import Path

from src.warehouse.build_warehouse import build_warehouse
from src.analysis.analyze_channels import run as run_channels
from src.analysis.analyze_funnel_retention import run as run_funnel
from src.analysis.analyze_incentive_did import run as run_did
from src.analysis.analyze_anti_sybil import run as run_sybil
from src.reporting.build_excel_weekly_report import run as run_excel
from src.reporting.export_tableau_marts import run as run_tableau
from src.reporting.generate_ab_design import run as run_ab

ROOT = Path(__file__).resolve().parent


def main() -> None:
    wh = build_warehouse()
    m_ch = run_channels()
    m_fn = run_funnel()
    m_did = run_did()
    m_syb = run_sybil()
    run_excel()
    tab = run_tableau()
    run_ab()

    summary = {
        "warehouse_rows": wh,
        "channels": m_ch,
        "funnel_lifecycle": m_fn,
        "incentive_did": m_did,
        "anti_sybil": m_syb,
        "tableau_exports": tab,
    }
    out = ROOT / "reports" / "metrics_summary.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("=== FULL PIPELINE COMPLETE ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
