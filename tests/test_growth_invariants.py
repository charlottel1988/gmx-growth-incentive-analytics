"""
Automated data-integrity, reconciliation & anti-leakage test suite
for `gmx-growth-incentive-analytics`.
"""

from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "gmx_growth.duckdb"


@pytest.fixture(scope="module")
def con():
    assert DB_PATH.exists(), f"Warehouse not built: {DB_PATH}"
    c = duckdb.connect(str(DB_PATH), read_only=True)
    yield c
    c.close()


def test_real_protocol_panel_both_chains_present(con):
    rows = con.execute("SELECT chain, COUNT(*) FROM dwd_protocol_daily GROUP BY 1 ORDER BY 1").fetchall()
    chains = dict(rows)
    assert "arbitrum" in chains and "avalanche" in chains
    assert chains["arbitrum"] >= 1000
    assert chains["avalanche"] >= 1000


def test_no_negative_volumes_or_rebates(con):
    neg_aff = con.execute("SELECT COUNT(*) FROM dwd_affiliate_hourly WHERE volume_usd < 0 OR rebates_usd < 0").fetchone()[0]
    neg_trd = con.execute("SELECT COUNT(*) FROM dwd_trader_hourly WHERE volume_usd < 0 OR discounts_usd < 0 OR affiliate_rewards_usd < 0").fetchone()[0]
    assert neg_aff == 0
    assert neg_trd == 0


def test_channel_volume_reconciles_with_hourly_facts(con):
    v_fact = con.execute("SELECT SUM(volume_usd) FROM dwd_affiliate_hourly").fetchone()[0]
    v_mart = con.execute("SELECT SUM(total_volume_usd) FROM ads_channel_performance").fetchone()[0]
    assert abs(v_fact - v_mart) < 1e-2


def test_right_censoring_calibration_on_retention(con):
    # No trader with first_trade_date > 2026-11-23 should have non-null retained_d7
    bad_d7 = con.execute("SELECT COUNT(*) FROM ads_acquisition_funnel WHERE first_trade_date > DATE '2026-11-23' AND retained_d7 IS NOT NULL").fetchone()[0]
    # No trader with first_trade_date > 2026-10-31 should have non-null retained_d30
    bad_d30 = con.execute("SELECT COUNT(*) FROM ads_acquisition_funnel WHERE first_trade_date > DATE '2026-10-31' AND retained_d30 IS NOT NULL").fetchone()[0]
    assert bad_d7 == 0
    assert bad_d30 == 0


def test_self_referral_flag_is_deterministic(con):
    bad = con.execute("""
        SELECT COUNT(*) FROM ads_sybil_audit
        WHERE (trader = affiliate AND risk_flag != 'SELF_REFERRAL_SAME_ADDRESS')
           OR (trader != affiliate AND risk_flag = 'SELF_REFERRAL_SAME_ADDRESS')
    """).fetchone()[0]
    assert bad == 0


def test_no_clean_organic_label_remaining(con):
    cnt = con.execute("SELECT COUNT(*) FROM ads_sybil_audit WHERE risk_flag = 'CLEAN_ORGANIC'").fetchone()[0]
    assert cnt == 0


def test_acquisition_funnel_one_row_per_unique_trader(con):
    total, uniq = con.execute("SELECT COUNT(*), COUNT(DISTINCT trader) FROM ads_acquisition_funnel").fetchone()
    assert total == uniq


def test_acquisition_funnel_volume_bounded_by_total_volume(con):
    f_vol = con.execute("SELECT SUM(total_volume_usd) FROM ads_acquisition_funnel").fetchone()[0]
    t_vol = con.execute("SELECT SUM(volume_usd) FROM dwd_trader_hourly").fetchone()[0]
    assert f_vol <= t_vol + 1e-2


def test_tier_labels_no_collision(con):
    collisions = con.execute("""
        SELECT tier_label, COUNT(DISTINCT tier_id) AS n_ids
        FROM dwd_referrer_tiers
        GROUP BY 1
        HAVING COUNT(DISTINCT tier_id) > 1
    """).fetchall()
    assert len(collisions) == 0


def test_excel_and_tableau_artifacts_exist():
    assert (ROOT / "reports" / "weekly_ops_report_2026-11.xlsx").exists()
    for fname in [
        "tableau_protocol_daily_did.csv",
        "tableau_channel_performance.csv",
        "tableau_funnel_monthly.csv",
        "tableau_trader_lifecycle.csv",
        "tableau_sybil_summary.csv",
    ]:
        p = ROOT / "data" / "tableau_exports" / fname
        assert p.exists() and p.stat().st_size > 100
