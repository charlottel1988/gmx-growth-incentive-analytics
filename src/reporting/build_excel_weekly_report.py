"""
Generate a formatted, formula-driven Excel Weekly Growth & Channel Operations Report
(`reports/weekly_ops_report_2026-11.xlsx`) directly from the real GMX v2 DuckDB warehouse.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "gmx_growth.duckdb"
OUT_PATH = ROOT / "reports" / "weekly_ops_report_2026-11.xlsx"

HEADER_FILL = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)
TITLE_FONT = Font(bold=True, size=13, color="0F172A")
SUB_FILL = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")


def style_sheet(ws, df, start_row: int = 3, title: str = "", money_cols: set[str] | None = None, pct_cols: set[str] | None = None):
    money_cols = money_cols or set()
    pct_cols = pct_cols or set()
    if title:
        ws["A1"] = title
        ws["A1"].font = TITLE_FONT

    cols = list(df.columns)
    for c_idx, col_name in enumerate(cols, 1):
        cell = ws.cell(row=start_row, column=c_idx, value=col_name)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")

    for r_idx, row in enumerate(df.itertuples(index=False), start_row + 1):
        for c_idx, val in enumerate(row, 1):
            col_name = cols[c_idx - 1]
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            if col_name in money_cols:
                cell.number_format = "$#,##0.00"
            elif col_name in pct_cols:
                cell.number_format = "0.00%"

    for c_idx, col_name in enumerate(cols, 1):
        max_len = max([len(str(col_name))] + [len(str(ws.cell(row=r, column=c_idx).value or "")) for r in range(start_row + 1, min(start_row + 60, ws.max_row + 1))])
        ws.column_dimensions[get_column_letter(c_idx)].width = min(max(max_len + 3, 12), 34)


def run() -> Path:
    con = duckdb.connect(str(DB_PATH), read_only=True)

    # Sheet 1: Weekly Channel Trend (ISO Weeks, 2026-06 to 2026-11)
    df_weekly = con.execute("""
        SELECT
            CAST(DATE_TRUNC('week', date_utc) AS VARCHAR) AS week_start_utc,
            COUNT(DISTINCT affiliate) AS active_affiliates,
            SUM(trades_count) AS total_trades,
            ROUND(SUM(volume_usd), 2) AS referred_volume_usd,
            ROUND(SUM(rebates_usd), 2) AS affiliate_rebates_usd
        FROM dwd_affiliate_hourly
        GROUP BY 1
        ORDER BY 1
    """).df()

    # Sheet 2: Channel Segment Summary
    df_seg = con.execute("""
        SELECT
            channel_segment,
            COUNT(*) AS affiliate_count,
            SUM(active_referred_traders) AS active_traders,
            ROUND(SUM(total_volume_usd), 2) AS volume_usd,
            ROUND(SUM(total_rebates_usd), 2) AS rebates_usd,
            ROUND(SUM(trader_discounts_usd), 2) AS discounts_usd,
            ROUND(SUM(total_channel_cost_usd), 2) AS total_cost_usd
        FROM ads_channel_performance
        GROUP BY 1
        ORDER BY volume_usd DESC
    """).df()

    # Sheet 3: Top 50 Affiliates (Pivot-ready)
    df_top50 = con.execute("""
        SELECT
            affiliate,
            tier_label,
            channel_segment,
            active_days,
            active_referred_traders,
            total_trades,
            ROUND(total_volume_usd, 2) AS total_volume_usd,
            ROUND(total_rebates_usd, 2) AS total_rebates_usd,
            ROUND(trader_discounts_usd, 2) AS trader_discounts_usd,
            ROUND(rebate_rate_bps, 2) AS rebate_rate_bps,
            ROUND(self_ref_volume_share, 4) AS self_ref_volume_share
        FROM ads_channel_performance
        ORDER BY total_volume_usd DESC
        LIMIT 50
    """).df()

    # Sheet 4: Anti-Sybil Watchlist (Top 50 flagged accounts)
    df_sybil = con.execute("""
        SELECT
            trader,
            affiliate,
            referral_code_decoded,
            risk_flag,
            active_days,
            ROUND(volume_usd, 2) AS volume_usd,
            ROUND(discounts_usd, 2) AS discounts_usd,
            ROUND(affiliate_rewards_usd, 2) AS affiliate_rewards_usd,
            ROUND(total_payout_usd, 2) AS total_payout_usd
        FROM ads_sybil_audit
        WHERE risk_flag != 'CLEAN_ORGANIC'
        ORDER BY total_payout_usd DESC
        LIMIT 50
    """).df()

    con.close()

    wb = openpyxl.Workbook()

    # 1. Weekly Trend Sheet with Live Excel Formulas (Rebate bps & WoW Volume Growth)
    ws1 = wb.active
    ws1.title = "Weekly_Channel_Trend"
    style_sheet(
        ws1,
        df_weekly,
        start_row=3,
        title="GMX v2 Arbitrum — Weekly Referral Channel Operations Report (Real On-Chain Data)",
        money_cols={"referred_volume_usd", "affiliate_rebates_usd"},
    )
    # Add formula columns F: Rebate_bps, G: WoW_Vol_Growth
    ws1.cell(row=3, column=6, value="rebate_rate_bps").fill = HEADER_FILL
    ws1.cell(row=3, column=6).font = HEADER_FONT
    ws1.cell(row=3, column=7, value="wow_volume_growth").fill = HEADER_FILL
    ws1.cell(row=3, column=7).font = HEADER_FONT
    last_r = 3 + len(df_weekly)
    for r in range(4, last_r + 1):
        c_bps = ws1.cell(row=r, column=6, value=f"=IF(D{r}>0, E{r}/D{r}*10000, 0)")
        c_bps.number_format = "0.00"
        if r > 4:
            c_wow = ws1.cell(row=r, column=7, value=f"=IF(D{r-1}>0, (D{r}-D{r-1})/D{r-1}, 0)")
            c_wow.number_format = "0.0%"
    # Totals row
    tot_r = last_r + 1
    ws1.cell(row=tot_r, column=1, value="TOTAL / AVG").font = Font(bold=True)
    ws1.cell(row=tot_r, column=2, value=f"=AVERAGE(B4:B{last_r})").number_format = "#,##0.0"
    ws1.cell(row=tot_r, column=3, value=f"=SUM(C4:C{last_r})").number_format = "#,##0"
    ws1.cell(row=tot_r, column=4, value=f"=SUM(D4:D{last_r})").number_format = "$#,##0.00"
    ws1.cell(row=tot_r, column=5, value=f"=SUM(E4:E{last_r})").number_format = "$#,##0.00"
    ws1.cell(row=tot_r, column=6, value=f"=IF(D{tot_r}>0, E{tot_r}/D{tot_r}*10000, 0)").number_format = "0.00"
    for c in range(1, 8):
        ws1.cell(row=tot_r, column=c).fill = SUB_FILL
        ws1.cell(row=tot_r, column=c).font = Font(bold=True)
    ws1.column_dimensions["F"].width = 18
    ws1.column_dimensions["G"].width = 20

    # 2. Segment Summary Sheet
    ws2 = wb.create_sheet("Channel_Segments")
    style_sheet(
        ws2,
        df_seg,
        start_row=3,
        title="Affiliate Channel Segmentation Summary (2026-06 to 2026-11)",
        money_cols={"volume_usd", "rebates_usd", "discounts_usd", "total_cost_usd"},
    )

    # 3. Top 50 Affiliates Sheet
    ws3 = wb.create_sheet("Top50_Affiliates")
    style_sheet(
        ws3,
        df_top50,
        start_row=3,
        title="Top 50 Affiliates by Referred Trading Volume (Pivot-Ready)",
        money_cols={"total_volume_usd", "total_rebates_usd", "trader_discounts_usd"},
        pct_cols={"self_ref_volume_share"},
    )

    # 4. Anti-Sybil Watchlist Sheet
    ws4 = wb.create_sheet("AntiSybil_Watchlist")
    style_sheet(
        ws4,
        df_sybil,
        start_row=3,
        title="Top 50 Flagged Referral Abuse / Self-Referral Accounts",
        money_cols={"volume_usd", "discounts_usd", "affiliate_rewards_usd", "total_payout_usd"},
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_PATH)
    print(f"[EXCEL] Saved {OUT_PATH} ({OUT_PATH.stat().st_size:,} bytes)")
    return OUT_PATH


if __name__ == "__main__":
    run()
