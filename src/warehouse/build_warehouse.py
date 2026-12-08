"""
Build the GMX v2 Growth, Referral Channel & Incentive Analytics Warehouse in DuckDB.

Layers:
  ods_*   : Raw ingested parquet tables (Arbitrum & Avalanche daily protocol panels,
            6-month Arbitrum referral census, ARB daily prices).
  dwd_*   : Cleaned, lowercase-normalized, timestamp-parsed fact & dimension tables.
  dws_*   : Daily / affiliate / trader aggregated summaries.
  ads_*   : Business-ready marts for Channel Quality, Acquisition Funnel, DiD Incentive
            Panel, Anti-Sybil / Self-Referral Audit, and Trader Lifecycle Segmentation.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "gmx_growth.duckdb"


def build_warehouse() -> dict:
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = duckdb.connect(str(DB_PATH))

    # 1. Load ODS tables directly from raw parquets
    raw_tables = {
        "ods_arb_protocol_daily": "arb_protocol_daily.parquet",
        "ods_avax_protocol_daily": "avax_protocol_daily.parquet",
        "ods_arb_price_daily": "arb_price_daily.parquet",
        "ods_affiliate_hourly": "arb_affiliate_hourly.parquet",
        "ods_trader_hourly": "arb_trader_hourly.parquet",
        "ods_affiliate_trader_hourly": "arb_affiliate_trader_hourly.parquet",
        "ods_first_referrals": "arb_first_referrals.parquet",
        "ods_referrer_tiers": "arb_referrer_tiers.parquet",
        "ods_trader_referrals": "arb_trader_referrals.parquet",
        "ods_referral_code_owners": "arb_referral_code_owners.parquet",
    }
    for tbl, fname in raw_tables.items():
        path = RAW_DIR / fname
        if not path.exists():
            raise FileNotFoundError(f"Missing raw file: {path}")
        con.execute(f"CREATE TABLE {tbl} AS SELECT * FROM read_parquet('{path}')")

    # 2. DWD layer: normalized addresses, UTC dates, unified protocol daily panel
    con.execute("""
    CREATE TABLE dwd_protocol_daily AS
    WITH combined AS (
        SELECT
            chain,
            CAST(date_utc AS DATE) AS date_utc,
            timestamp,
            COALESCE(volumeUsd, 0.0) AS total_volume_usd,
            COALESCE(marginVolumeUsd, 0.0) AS margin_volume_usd,
            COALESCE(swapVolumeUsd, 0.0) AS swap_volume_usd,
            COALESCE(depositVolumeUsd, 0.0) AS deposit_volume_usd,
            COALESCE(withdrawalVolumeUsd, 0.0) AS withdrawal_volume_usd,
            COALESCE(totalPositionFeeUsd, 0.0) AS position_fee_usd,
            COALESCE(totalBorrowingFeeUsd, 0.0) AS borrowing_fee_usd,
            COALESCE(totalLiquidationFeeUsd, 0.0) AS liquidation_fee_usd,
            COALESCE(totalFeeUsdForPool, 0.0) + COALESCE(totalFeeReceiverUsd, 0.0) AS swap_fee_usd
        FROM (
            SELECT * FROM ods_arb_protocol_daily
            UNION ALL
            SELECT * FROM ods_avax_protocol_daily
        )
    )
    SELECT
        c.*,
        (c.position_fee_usd + c.borrowing_fee_usd + c.liquidation_fee_usd + c.swap_fee_usd) AS total_fee_usd,
        p.arb_close_usd,
        CASE
            WHEN c.date_utc BETWEEN DATE '2023-08-01' AND DATE '2023-08-14' THEN 'LAUNCH_RAMP'
            WHEN c.date_utc BETWEEN DATE '2023-08-15' AND DATE '2023-11-07' THEN 'PRE_STIP'
            WHEN c.date_utc BETWEEN DATE '2023-11-08' AND DATE '2024-03-29' THEN 'STIP_ACTIVE'
            WHEN c.date_utc BETWEEN DATE '2024-03-30' AND DATE '2024-06-15' THEN 'POST_STIP_COOLDOWN'
            WHEN c.date_utc BETWEEN DATE '2024-06-16' AND DATE '2024-09-15' THEN 'LTIPP_STIP_BRIDGE'
            WHEN c.date_utc >= DATE '2024-09-16' THEN 'POST_INCENTIVE_ORGANIC'
            ELSE 'LAUNCH_RAMP'
        END AS incentive_regime,
        CASE WHEN c.chain = 'arbitrum' THEN 1 ELSE 0 END AS is_treated_chain
    FROM combined c
    LEFT JOIN ods_arb_price_daily p
      ON CAST(p.date_utc AS DATE) = c.date_utc
    WHERE c.date_utc >= DATE '2023-08-01' AND c.date_utc <= DATE '2026-12-06'
    ORDER BY c.chain, c.date_utc;
    """)

    # DWD: Affiliate hourly (normalized lowercase address)
    con.execute("""
    CREATE TABLE dwd_affiliate_hourly AS
    SELECT
        id,
        LOWER(affiliate) AS affiliate,
        timestamp,
        CAST(to_timestamp(timestamp) AT TIME ZONE 'UTC' AS DATE) AS date_utc,
        DATE_TRUNC('month', CAST(to_timestamp(timestamp) AT TIME ZONE 'UTC' AS DATE)) AS month_utc,
        volume_usd,
        trades_count,
        rebates_usd
    FROM ods_affiliate_hourly;
    """)

    # DWD: Trader hourly (normalized + joined to exact current trader->affiliate mapping)
    con.execute("""
    CREATE TABLE dwd_trader_referrals AS
    SELECT
        LOWER(trader) AS trader,
        LOWER(affiliate) AS affiliate,
        referral_code,
        referral_code_decoded,
        updated_at_ts,
        CAST(to_timestamp(updated_at_ts) AT TIME ZONE 'UTC' AS DATE) AS updated_date_utc,
        CASE WHEN LOWER(trader) = LOWER(affiliate) THEN TRUE ELSE FALSE END AS is_self_referral
    FROM ods_trader_referrals;
    """)

    con.execute("""
    CREATE TABLE dwd_trader_hourly AS
    SELECT
        t.id,
        LOWER(t.trader) AS trader,
        r.affiliate,
        r.referral_code,
        r.referral_code_decoded,
        COALESCE(r.is_self_referral, FALSE) AS is_self_referral,
        t.timestamp,
        CAST(to_timestamp(t.timestamp) AT TIME ZONE 'UTC' AS DATE) AS date_utc,
        DATE_TRUNC('month', CAST(to_timestamp(t.timestamp) AT TIME ZONE 'UTC' AS DATE)) AS month_utc,
        t.volume_usd,
        t.discounts_usd,
        t.affiliate_rewards_usd,
        (t.discounts_usd + t.affiliate_rewards_usd) AS total_referral_payout_usd
    FROM ods_trader_hourly t
    LEFT JOIN dwd_trader_referrals r
      ON LOWER(t.trader) = r.trader;
    """)

    # DWD: First referral bindings — strictly deduplicated to 1 earliest binding per trader
    con.execute("""
    CREATE TABLE dwd_first_referrals AS
    WITH dedup AS (
        SELECT
            f.id,
            LOWER(f.trader) AS trader,
            f.referral_code,
            f.referral_code_decoded,
            LOWER(o.owner) AS code_owner_affiliate,
            CASE WHEN LOWER(f.trader) = LOWER(o.owner) THEN TRUE ELSE FALSE END AS is_self_bound,
            f.timestamp AS bind_ts,
            CAST(to_timestamp(f.timestamp) AT TIME ZONE 'UTC' AS DATE) AS bind_date_utc,
            DATE_TRUNC('month', CAST(to_timestamp(f.timestamp) AT TIME ZONE 'UTC' AS DATE)) AS bind_month_utc,
            ROW_NUMBER() OVER (PARTITION BY LOWER(f.trader) ORDER BY f.timestamp ASC, f.id ASC) AS rn
        FROM ods_first_referrals f
        LEFT JOIN ods_referral_code_owners o
          ON f.referral_code = o.referral_code
    )
    SELECT
        id, trader, referral_code, referral_code_decoded, code_owner_affiliate,
        is_self_bound, bind_ts, bind_date_utc, bind_month_utc
    FROM dedup
    WHERE rn = 1;
    """)

    # DWD: Referrer Tiers — zero label collisions across all on-chain tierId values (0..7)
    con.execute("""
    CREATE TABLE dwd_referrer_tiers AS
    SELECT
        LOWER(affiliate) AS affiliate,
        CAST(tier_id AS INTEGER) AS tier_id,
        CASE CAST(tier_id AS INTEGER)
            WHEN 0 THEN 'Tier 0 (Standard)'
            WHEN 1 THEN 'Tier 1 (Partner)'
            WHEN 2 THEN 'Tier 2 (VIP Partner)'
            WHEN 3 THEN 'Tier 3 (Official Discount)'
            WHEN 4 THEN 'Tier 4 (Official Discount)'
            WHEN 5 THEN 'Tier 5 (Custom Partner)'
            WHEN 6 THEN 'Tier 6 (Custom Partner)'
            WHEN 7 THEN 'Tier 7 (Custom Partner)'
            ELSE 'Tier ' || CAST(tier_id AS VARCHAR)
        END AS tier_label
    FROM ods_referrer_tiers;
    """)

    # 3. DWS & ADS Marts

    # ADS 1: Channel / Affiliate Performance Summary (6-month census)
    con.execute("""
    CREATE TABLE ads_channel_performance AS
    WITH aff_agg AS (
        SELECT
            affiliate,
            COUNT(DISTINCT date_utc) AS active_days,
            SUM(trades_count) AS total_trades,
            SUM(volume_usd) AS total_volume_usd,
            SUM(rebates_usd) AS total_rebates_usd,
            MIN(date_utc) AS first_active_date,
            MAX(date_utc) AS last_active_date
        FROM dwd_affiliate_hourly
        GROUP BY affiliate
    ),
    trd_agg AS (
        SELECT
            affiliate,
            COUNT(DISTINCT trader) AS active_referred_traders,
            SUM(CASE WHEN is_self_referral THEN 1 ELSE 0 END) AS self_ref_hours,
            COUNT(DISTINCT CASE WHEN is_self_referral THEN trader END) AS self_ref_traders,
            SUM(CASE WHEN is_self_referral THEN volume_usd ELSE 0.0 END) AS self_ref_volume_usd,
            SUM(CASE WHEN is_self_referral THEN affiliate_rewards_usd + discounts_usd ELSE 0.0 END) AS self_ref_payout_usd,
            SUM(discounts_usd) AS trader_discounts_usd,
            SUM(affiliate_rewards_usd) AS mapped_affiliate_rewards_usd
        FROM dwd_trader_hourly
        WHERE affiliate IS NOT NULL
        GROUP BY affiliate
    ),
    bound_agg AS (
        SELECT
            code_owner_affiliate AS affiliate,
            COUNT(DISTINCT trader) AS new_bound_traders,
            COUNT(DISTINCT referral_code) AS active_codes
        FROM dwd_first_referrals
        WHERE code_owner_affiliate IS NOT NULL
        GROUP BY code_owner_affiliate
    ),
    net_agg AS (
        SELECT
            LOWER(affiliate) AS affiliate,
            SUM(traders_gained) AS traders_gained,
            SUM(traders_graduated) AS traders_graduated,
            SUM(traders_lost) AS traders_lost,
            SUM(traders_net) AS traders_net
        FROM ods_affiliate_trader_hourly
        GROUP BY LOWER(affiliate)
    )
    SELECT
        a.affiliate,
        COALESCE(rt.tier_id, 0) AS tier_id,
        COALESCE(rt.tier_label, 'Tier 0 (Standard)') AS tier_label,
        a.active_days,
        a.total_trades,
        a.total_volume_usd,
        a.total_rebates_usd,
        COALESCE(t.trader_discounts_usd, 0.0) AS trader_discounts_usd,
        (a.total_rebates_usd + COALESCE(t.trader_discounts_usd, 0.0)) AS total_channel_cost_usd,
        CASE WHEN a.total_volume_usd > 0 THEN a.total_rebates_usd / a.total_volume_usd * 10000.0 ELSE 0.0 END AS rebate_rate_bps,
        COALESCE(t.active_referred_traders, 0) AS active_referred_traders,
        COALESCE(b.new_bound_traders, 0) AS new_bound_traders,
        COALESCE(b.active_codes, 0) AS active_codes,
        COALESCE(n.traders_gained, 0) AS traders_gained,
        COALESCE(n.traders_graduated, 0) AS traders_graduated,
        COALESCE(n.traders_lost, 0) AS traders_lost,
        COALESCE(t.self_ref_traders, 0) AS self_ref_traders,
        COALESCE(t.self_ref_volume_usd, 0.0) AS self_ref_volume_usd,
        COALESCE(t.self_ref_payout_usd, 0.0) AS self_ref_payout_usd,
        CASE WHEN a.total_volume_usd > 0 THEN COALESCE(t.self_ref_volume_usd, 0.0) / a.total_volume_usd ELSE 0.0 END AS self_ref_volume_share,
        CASE
            WHEN COALESCE(t.self_ref_traders, 0) > 0 AND COALESCE(t.active_referred_traders, 0) <= 1 THEN 'SELF_REFERRAL_ONLY'
            WHEN a.total_volume_usd >= 50000000 AND COALESCE(t.active_referred_traders, 0) >= 20 THEN 'KEY_PARTNER_KOL'
            WHEN a.total_volume_usd >= 5000000 AND COALESCE(t.active_referred_traders, 0) >= 5 THEN 'GROWTH_AFFILIATE'
            WHEN a.total_volume_usd >= 500000 THEN 'MID_AFFILIATE'
            ELSE 'LONG_TAIL'
        END AS channel_segment,
        a.first_active_date,
        a.last_active_date
    FROM aff_agg a
    LEFT JOIN dwd_referrer_tiers rt ON a.affiliate = rt.affiliate
    LEFT JOIN trd_agg t ON a.affiliate = t.affiliate
    LEFT JOIN bound_agg b ON a.affiliate = b.affiliate
    LEFT JOIN net_agg n ON a.affiliate = n.affiliate
    ORDER BY a.total_volume_usd DESC;
    """)

    # ADS 2: Acquisition Funnel & Cohort Retention (1 row per unique bound trader;
    # timestamp-level comparison with explicit same-hour ambiguity & fixed D7/D30 bind conversion)
    con.execute("""
    CREATE TABLE ads_acquisition_funnel AS
    WITH base_binds AS (
        SELECT
            *,
            CAST(FLOOR(bind_ts / 3600.0) * 3600 AS BIGINT) AS bind_hour_ts
        FROM dwd_first_referrals
    ),
    -- Strictly post-bind hour (t.timestamp > bind_ts)
    strict_post AS (
        SELECT
            f.trader,
            MIN(t.date_utc) AS first_trade_date_strict,
            MIN(t.timestamp) AS first_trade_ts_strict,
            COUNT(DISTINCT t.date_utc) AS active_days_strict,
            SUM(t.volume_usd) AS volume_usd_strict
        FROM base_binds f
        JOIN dwd_trader_hourly t
          ON f.trader = t.trader AND t.timestamp > f.bind_ts
        GROUP BY f.trader
    ),
    -- Inclusive post-bind (t.timestamp >= bind_hour_ts, includes same-hour ambiguous bucket)
    incl_post AS (
        SELECT
            f.trader,
            MIN(t.date_utc) AS first_trade_date,
            MIN(t.timestamp) AS first_trade_ts,
            MAX(t.date_utc) AS last_trade_date,
            COUNT(DISTINCT t.date_utc) AS active_trade_days,
            SUM(t.volume_usd) AS total_volume_usd,
            SUM(t.discounts_usd) AS total_discounts_usd,
            SUM(t.affiliate_rewards_usd) AS total_affiliate_rewards_usd,
            MAX(CASE WHEN t.timestamp = f.bind_hour_ts THEN 1 ELSE 0 END) AS has_same_hour_ambiguous_trade
        FROM base_binds f
        JOIN dwd_trader_hourly t
          ON f.trader = t.trader AND t.timestamp >= f.bind_hour_ts
        GROUP BY f.trader
    ),
    -- Strictly pre-bind hour (t.timestamp < bind_hour_ts) -> existing trader binding a new code
    pre_bind AS (
        SELECT DISTINCT f.trader
        FROM base_binds f
        JOIN dwd_trader_hourly t
          ON f.trader = t.trader AND t.timestamp < f.bind_hour_ts
    ),
    -- Retention computed relative to first_trade_date (both exact day +7/+30 AND interval repeat)
    trader_retention AS (
        SELECT
            t.trader,
            MAX(CASE WHEN t.date_utc = a.first_trade_date + INTERVAL 7 DAY THEN 1 ELSE 0 END) AS exact_d7,
            MAX(CASE WHEN t.date_utc = a.first_trade_date + INTERVAL 30 DAY THEN 1 ELSE 0 END) AS exact_d30,
            MAX(CASE WHEN t.date_utc BETWEEN a.first_trade_date + INTERVAL 1 DAY AND a.first_trade_date + INTERVAL 7 DAY THEN 1 ELSE 0 END) AS roll_d1_d7,
            MAX(CASE WHEN t.date_utc BETWEEN a.first_trade_date + INTERVAL 8 DAY AND a.first_trade_date + INTERVAL 30 DAY THEN 1 ELSE 0 END) AS roll_d8_d30
        FROM (SELECT DISTINCT trader, date_utc FROM dwd_trader_hourly) t
        JOIN incl_post a ON t.trader = a.trader
        GROUP BY t.trader
    )
    SELECT
        f.trader,
        f.bind_ts,
        f.bind_date_utc,
        f.bind_month_utc,
        f.referral_code_decoded,
        f.code_owner_affiliate,
        f.is_self_bound,
        CASE
            WHEN f.is_self_bound THEN 'Self-Bound Referral'
            WHEN UPPER(COALESCE(f.referral_code_decoded, '')) LIKE '%DIRECT_GMX%'
              OR UPPER(COALESCE(f.referral_code_decoded, '')) LIKE '%EARNED_TRADER_DISCOUNT%' THEN 'Official GMX Protocol Code'
            WHEN f.code_owner_affiliate IS NULL OR TRIM(COALESCE(f.referral_code_decoded, '')) = '' THEN 'UNKNOWN'
            ELSE 'External Affiliate / KOL'
        END AS acquisition_source,
        CASE WHEN pre.trader IS NOT NULL THEN TRUE ELSE FALSE END AS had_pre_bind_trades,
        COALESCE(a.has_same_hour_ambiguous_trade, 0) AS has_same_hour_ambiguous_trade,
        CASE WHEN a.first_trade_date IS NOT NULL THEN 1 ELSE 0 END AS converted_to_trade,
        CASE WHEN sp.first_trade_date_strict IS NOT NULL THEN 1 ELSE 0 END AS converted_strict_post_hour,
        -- Fixed-window bind-to-trade conversion (right-censoring calibrated)
        CASE
            WHEN f.bind_date_utc > DATE '2026-11-23' THEN NULL
            WHEN a.first_trade_date IS NOT NULL AND a.first_trade_date <= f.bind_date_utc + INTERVAL 7 DAY THEN 1
            ELSE 0
        END AS converted_within_d7_of_bind,
        CASE
            WHEN f.bind_date_utc > DATE '2026-10-31' THEN NULL
            WHEN a.first_trade_date IS NOT NULL AND a.first_trade_date <= f.bind_date_utc + INTERVAL 30 DAY THEN 1
            ELSE 0
        END AS converted_within_d30_of_bind,
        a.first_trade_date,
        CASE WHEN a.first_trade_date IS NOT NULL THEN DATE_DIFF('day', f.bind_date_utc, a.first_trade_date) ELSE NULL END AS days_to_first_trade,
        -- Exact D7 / D30 retention (right-censoring calibrated)
        CASE WHEN a.first_trade_date IS NULL OR a.first_trade_date > DATE '2026-11-23' THEN NULL ELSE COALESCE(r.exact_d7, 0) END AS exact_d7_retained,
        CASE WHEN a.first_trade_date IS NULL OR a.first_trade_date > DATE '2026-10-31' THEN NULL ELSE COALESCE(r.exact_d30, 0) END AS exact_d30_retained,
        -- Rolling interval repeat rates (right-censoring calibrated)
        CASE WHEN a.first_trade_date IS NULL OR a.first_trade_date > DATE '2026-11-23' THEN NULL ELSE COALESCE(r.roll_d1_d7, 0) END AS retained_d7,
        CASE WHEN a.first_trade_date IS NULL OR a.first_trade_date > DATE '2026-10-31' THEN NULL ELSE COALESCE(r.roll_d8_d30, 0) END AS retained_d30,
        COALESCE(a.active_trade_days, 0) AS active_trade_days,
        COALESCE(a.total_volume_usd, 0.0) AS total_volume_usd,
        COALESCE(sp.volume_usd_strict, 0.0) AS strict_post_bind_volume_usd,
        COALESCE(a.total_discounts_usd, 0.0) AS total_discounts_usd,
        COALESCE(a.total_affiliate_rewards_usd, 0.0) AS total_affiliate_rewards_usd
    FROM base_binds f
    LEFT JOIN incl_post a ON f.trader = a.trader
    LEFT JOIN strict_post sp ON f.trader = sp.trader
    LEFT JOIN pre_bind pre ON f.trader = pre.trader
    LEFT JOIN trader_retention r ON f.trader = r.trader;
    """)

    # ADS 3: Trader Lifecycle Segmentation (as of 2026-11-30, strictly point-in-time)
    con.execute("""
    CREATE TABLE ads_trader_lifecycle AS
    WITH base AS (
        SELECT
            trader,
            MAX(affiliate) AS affiliate,
            MAX(referral_code_decoded) AS referral_code_decoded,
            BOOL_OR(is_self_referral) AS is_self_referral,
            MIN(date_utc) AS first_active_date,
            MAX(date_utc) AS last_active_date,
            DATE_DIFF('day', MAX(date_utc), DATE '2026-11-30') AS recency_days,
            COUNT(DISTINCT date_utc) AS active_days,
            COUNT(*) AS active_hours,
            SUM(volume_usd) AS total_volume_usd,
            SUM(CASE WHEN date_utc >= DATE '2026-11-01' THEN volume_usd ELSE 0.0 END) AS vol_last_30d_usd,
            SUM(discounts_usd) AS total_discounts_usd,
            SUM(affiliate_rewards_usd) AS total_affiliate_rewards_usd
        FROM dwd_trader_hourly
        GROUP BY trader
    )
    SELECT
        *,
        CASE
            WHEN first_active_date >= DATE '2026-11-16' THEN 'NEW'
            WHEN recency_days <= 14 AND active_days >= 10 AND total_volume_usd >= 100000 THEN 'MATURE_CORE'
            WHEN recency_days <= 14 THEN 'GROWING'
            WHEN recency_days BETWEEN 15 AND 45 THEN 'DORMANT_AT_RISK'
            ELSE 'CHURNED'
        END AS lifecycle_stage
    FROM base;
    """)

    # ADS 4: Anti-Sybil / Rebate Abuse Audit Table (trader-level + affiliate-level flags)
    con.execute("""
    CREATE TABLE ads_sybil_audit AS
    WITH aff_trader_counts AS (
        SELECT
            affiliate,
            COUNT(DISTINCT trader) AS affiliate_unique_traders,
            SUM(volume_usd) AS affiliate_mapped_volume_usd
        FROM dwd_trader_hourly
        WHERE affiliate IS NOT NULL
        GROUP BY affiliate
    ),
    trader_stats AS (
        SELECT
            trader,
            MAX(affiliate) AS affiliate,
            MAX(referral_code_decoded) AS referral_code_decoded,
            BOOL_OR(is_self_referral) AS is_self_referral,
            COUNT(DISTINCT date_utc) AS active_days,
            COUNT(*) AS active_hours,
            SUM(volume_usd) AS volume_usd,
            SUM(discounts_usd) AS discounts_usd,
            SUM(affiliate_rewards_usd) AS affiliate_rewards_usd,
            SUM(total_referral_payout_usd) AS total_payout_usd,
            MAX(volume_usd) / NULLIF(SUM(volume_usd), 0) AS max_hour_volume_share
        FROM dwd_trader_hourly
        GROUP BY trader
    )
    SELECT
        t.*,
        c.affiliate_unique_traders,
        t.volume_usd / NULLIF(c.affiliate_mapped_volume_usd, 0) AS share_of_affiliate_volume,
        CASE
            WHEN t.is_self_referral THEN 'SELF_REFERRAL_SAME_ADDRESS'
            WHEN c.affiliate_unique_traders = 1 AND t.volume_usd >= 100000 THEN 'MANUAL_REVIEW_1TO1_PROXY'
            WHEN c.affiliate_unique_traders <= 2 AND (t.volume_usd / NULLIF(c.affiliate_mapped_volume_usd, 0)) >= 0.95 AND t.volume_usd >= 100000 THEN 'MANUAL_REVIEW_CAPTIVE_AFFILIATE'
            WHEN t.active_days <= 2 AND t.volume_usd >= 500000 AND t.max_hour_volume_share >= 0.60 THEN 'MANUAL_REVIEW_BURST_VOLUME'
            ELSE 'NO_RULE_HIT'
        END AS risk_flag
    FROM trader_stats t
    LEFT JOIN aff_trader_counts c ON t.affiliate = c.affiliate;
    """)

    # Summary stats
    summary = {}
    for tbl in [
        "dwd_protocol_daily",
        "dwd_affiliate_hourly",
        "dwd_trader_hourly",
        "dwd_first_referrals",
        "ads_channel_performance",
        "ads_acquisition_funnel",
        "ads_trader_lifecycle",
        "ads_sybil_audit",
    ]:
        summary[tbl] = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
    con.close()
    print("=== DuckDB Warehouse Built Successfully ===")
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    build_warehouse()
