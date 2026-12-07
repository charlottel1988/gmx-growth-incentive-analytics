-- ============================================================================
-- GMX v2 Growth, Referral Channel, Incentive DiD & Anti-Sybil SQL Casebook
-- Engine: DuckDB SQL (compatible with PostgreSQL / ClickHouse / Trino idioms)
-- ============================================================================

-- Q1. Monthly Affiliate Channel KPIs (Active, Effective >=$100K, Volume, Rebate bps)
WITH monthly_aff AS (
    SELECT
        month_utc,
        affiliate,
        SUM(trades_count) AS trades_count,
        SUM(volume_usd) AS volume_usd,
        SUM(rebates_usd) AS rebates_usd
    FROM dwd_affiliate_hourly
    GROUP BY 1, 2
)
SELECT
    month_utc,
    COUNT(DISTINCT affiliate) AS active_affiliates,
    COUNT(DISTINCT CASE WHEN volume_usd >= 100000 THEN affiliate END) AS effective_affiliates_100k,
    SUM(trades_count) AS total_trades,
    ROUND(SUM(volume_usd) / 1e6, 2) AS volume_m_usd,
    ROUND(SUM(rebates_usd) / 1e3, 2) AS rebates_k_usd,
    ROUND(SUM(rebates_usd) / NULLIF(SUM(volume_usd), 0) * 10000, 2) AS effective_rebate_bps
FROM monthly_aff
GROUP BY 1
ORDER BY 1;

-- Q2. Affiliate Pareto Concentration (Cumulative Volume Share via Window Functions)
WITH ranked AS (
    SELECT
        affiliate,
        total_volume_usd,
        ROW_NUMBER() OVER (ORDER BY total_volume_usd DESC) AS rk,
        COUNT(*) OVER () AS total_affiliates,
        SUM(total_volume_usd) OVER (ORDER BY total_volume_usd DESC) / SUM(total_volume_usd) OVER () AS cum_vol_share
    FROM ads_channel_performance
)
SELECT
    rk,
    ROUND(rk * 100.0 / total_affiliates, 2) AS top_pct_affiliates,
    ROUND(cum_vol_share * 100.0, 2) AS cum_volume_share_pct
FROM ranked
WHERE rk IN (1, 5, 10, 20, 50, 100)
ORDER BY rk;

-- Q3. End-to-End Acquisition Funnel by Monthly Bind Cohort (Right-Censoring Calibrated)
SELECT
    bind_month_utc,
    COUNT(*) AS bound_traders,
    SUM(converted_to_trade) AS converted_traders,
    ROUND(AVG(converted_to_trade) * 100, 2) AS conv_rate_pct,
    ROUND(SUM(COALESCE(retained_d7, 0)) * 100.0 / NULLIF(COUNT(retained_d7), 0), 2) AS d7_repeat_pct,
    ROUND(SUM(COALESCE(retained_d30, 0)) * 100.0 / NULLIF(COUNT(retained_d30), 0), 2) AS d30_retained_pct,
    ROUND(SUM(total_volume_usd) / 1e6, 2) AS cohort_volume_m_usd
FROM ads_acquisition_funnel
GROUP BY 1
ORDER BY 1;

-- Q4. Natural-Experiment DiD Regime Summary (Arbitrum Treated vs. Avalanche Control)
SELECT
    chain,
    incentive_regime,
    COUNT(*) AS days,
    ROUND(AVG(total_volume_usd) / 1e6, 2) AS avg_daily_vol_m,
    ROUND(AVG(total_fee_usd) / 1e3, 2) AS avg_daily_fee_k,
    ROUND(SUM(total_volume_usd) / 1e9, 2) AS total_vol_b,
    ROUND(SUM(total_fee_usd) / 1e6, 2) AS total_fee_m
FROM dwd_protocol_daily
WHERE date_utc BETWEEN DATE '2023-08-01' AND DATE '2024-12-31'
GROUP BY 1, 2
ORDER BY 1, MIN(date_utc);

-- Q5. Anti-Sybil & Self-Referral Subsidy Leakage Audit
SELECT
    risk_flag,
    COUNT(*) AS traders,
    ROUND(SUM(volume_usd) / 1e6, 2) AS volume_m_usd,
    ROUND(SUM(total_payout_usd) / 1e3, 2) AS total_payout_k_usd,
    ROUND(SUM(total_payout_usd) * 100.0 / SUM(SUM(total_payout_usd)) OVER (), 2) AS payout_share_pct
FROM ads_sybil_audit
GROUP BY 1
ORDER BY total_payout_k_usd DESC;

-- Q6. Trader Lifecycle Distribution & 30-Day Revenue Concentration
SELECT
    lifecycle_stage,
    COUNT(*) AS traders,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS trader_share_pct,
    ROUND(SUM(total_volume_usd) / 1e6, 2) AS vol_6m_m_usd,
    ROUND(SUM(vol_last_30d_usd) / 1e6, 2) AS vol_30d_m_usd,
    MEDIAN(active_days) AS median_active_days
FROM ads_trader_lifecycle
GROUP BY 1
ORDER BY vol_6m_m_usd DESC;
