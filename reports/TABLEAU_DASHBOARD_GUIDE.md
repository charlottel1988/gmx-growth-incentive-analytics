# Tableau Public Dashboard Guide (`TABLEAU_DASHBOARD_GUIDE.md`)

All 5 BI-ready wide tables in `data/tableau_exports/` are generated directly from the real GMX v2 DuckDB warehouse and can be uploaded straight to **Tableau Public** (free, zero database server needed):

| CSV File | Recommended Tableau Sheet | Key Visuals & Filters |
| --- | --- | --- |
| `tableau_protocol_daily_did.csv` | **1. Incentive DiD & ROI** | Dual-axis line chart of 14d rolling volume & fees (`Arbitrum` vs `Avalanche`), shaded `STIP_ACTIVE` & `LTIPP_STIP_BRIDGE` bands, `incentive_regime` filter |
| `tableau_channel_performance.csv` | **2. Affiliate Channel Quality** | Pareto bar+line chart of Top Affiliates, Scatter plot (`active_referred_traders` vs `total_volume_usd`, colored by `channel_segment`), `tier_label` filter |
| `tableau_funnel_monthly.csv` | **3. Acquisition Funnel & Retention** | Monthly cohort lines (`Bind -> Trade Conv %`, `D7 Repeat %`, `D30 Retained %`) split by `source_type` |
| `tableau_trader_lifecycle.csv` | **4. Lifecycle & Value Share** | Side-by-side bar comparing `% of Traders` vs `% of 6M Volume` across the 5 lifecycle stages |
| `tableau_sybil_summary.csv` | **5. Risk-Signal Associated Payout** | Horizontal bar of total referral payout ($K) by `risk_flag` highlighting `SELF_REFERRAL_SAME_ADDRESS`, `MANUAL_REVIEW_*` & `NO_RULE_HIT` |

### 3-Minute Publish Steps
1. Open [Tableau Public](https://public.tableau.com/) → **Create** → **Web Authoring** (or Tableau Public Desktop).
2. Upload the 5 CSV files from `data/tableau_exports/`.
3. Build the 4 sheets above and combine them into one `GMX v2 Growth & Incentive Executive Dashboard`.
4. Click **Publish** and paste your public URL into the top badge of `README.md`.
