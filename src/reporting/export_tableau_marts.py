"""
Export clean, BI-ready CSV wide tables into `data/tableau_exports/` for direct upload
to Tableau Public (zero database server required).
"""

from __future__ import annotations

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "gmx_growth.duckdb"
EXPORT_DIR = ROOT / "data" / "tableau_exports"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def run() -> dict[str, int]:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    exports = {
        "tableau_protocol_daily_did.csv": """
            SELECT
                chain,
                CAST(date_utc AS VARCHAR) AS date_utc,
                incentive_regime,
                is_treated_chain,
                ROUND(total_volume_usd, 2) AS total_volume_usd,
                ROUND(margin_volume_usd, 2) AS margin_volume_usd,
                ROUND(swap_volume_usd, 2) AS swap_volume_usd,
                ROUND(total_fee_usd, 2) AS total_fee_usd,
                ROUND(arb_close_usd, 4) AS arb_close_usd
            FROM dwd_protocol_daily
            ORDER BY chain, date_utc
        """,
        "tableau_channel_performance.csv": """
            SELECT
                affiliate,
                tier_label,
                channel_segment,
                active_days,
                total_trades,
                ROUND(total_volume_usd, 2) AS total_volume_usd,
                ROUND(total_rebates_usd, 2) AS total_rebates_usd,
                ROUND(trader_discounts_usd, 2) AS trader_discounts_usd,
                ROUND(total_channel_cost_usd, 2) AS total_channel_cost_usd,
                ROUND(rebate_rate_bps, 2) AS rebate_rate_bps,
                active_referred_traders,
                new_bound_traders,
                ROUND(self_ref_volume_share, 4) AS self_ref_volume_share
            FROM ads_channel_performance
            ORDER BY total_volume_usd DESC
        """,
        "tableau_funnel_monthly.csv": """
            SELECT
                CAST(bind_month_utc AS VARCHAR) AS bind_month,
                CASE
                    WHEN is_self_bound THEN 'Self-Bound Referral'
                    WHEN UPPER(COALESCE(referral_code_decoded, '')) LIKE '%DIRECT_GMX%' THEN 'Official GMX Direct'
                    ELSE 'External Affiliate / KOL'
                END AS source_type,
                COUNT(*) AS bound_traders,
                SUM(converted_to_trade) AS converted_traders,
                COUNT(retained_d7) AS d7_eligible,
                SUM(COALESCE(retained_d7, 0)) AS d7_retained,
                COUNT(retained_d30) AS d30_eligible,
                SUM(COALESCE(retained_d30, 0)) AS d30_retained,
                ROUND(SUM(total_volume_usd), 2) AS cohort_volume_usd
            FROM ads_acquisition_funnel
            GROUP BY 1, 2
            ORDER BY 1, 2
        """,
        "tableau_trader_lifecycle.csv": """
            SELECT
                lifecycle_stage,
                is_self_referral,
                COUNT(*) AS trader_count,
                ROUND(SUM(total_volume_usd), 2) AS volume_usd,
                ROUND(SUM(vol_last_30d_usd), 2) AS vol_30d_usd,
                ROUND(SUM(total_discounts_usd + total_affiliate_rewards_usd), 2) AS total_payout_usd,
                MEDIAN(active_days) AS median_active_days
            FROM ads_trader_lifecycle
            GROUP BY 1, 2
            ORDER BY volume_usd DESC
        """,
        "tableau_sybil_summary.csv": """
            SELECT
                risk_flag,
                COUNT(*) AS trader_count,
                ROUND(SUM(volume_usd), 2) AS volume_usd,
                ROUND(SUM(discounts_usd), 2) AS discounts_usd,
                ROUND(SUM(affiliate_rewards_usd), 2) AS affiliate_rewards_usd,
                ROUND(SUM(total_payout_usd), 2) AS total_payout_usd
            FROM ads_sybil_audit
            GROUP BY 1
            ORDER BY total_payout_usd DESC
        """,
    }
    counts = {}
    for fname, sql in exports.items():
        df = con.execute(sql).df()
        out = EXPORT_DIR / fname
        df.to_csv(out, index=False)
        counts[fname] = len(df)
    con.close()
    print("[TABLEAU_EXPORTS]", counts)
    return counts


if __name__ == "__main__":
    run()
