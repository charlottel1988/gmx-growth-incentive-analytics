"""
Idempotent cursor-paginated data fetcher for GMX v2 (Arbitrum & Avalanche)
via official public Subsquid GraphQL endpoints.

Strict Data Integrity Policy:
- 100% real on-chain indexed data from GMX v2 Subsquid.
- Zero synthetic users, zero simulated trades, zero fabricated labels.
- Scales 1e30 USD integers via Python Decimal/float conversion after raw capture.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

ARB_URL = "https://gmx.squids.live/gmx-synthetics-arbitrum:prod/api/graphql"
AVAX_URL = "https://gmx.squids.live/gmx-synthetics-avalanche:prod/api/graphql"

# 6 complete UTC months for referral channel / funnel / anti-sybil census
WINDOW_START_UTC = dt.datetime(2026, 6, 1, 0, 0, 0, tzinfo=dt.timezone.utc)
WINDOW_END_UTC = dt.datetime(2026, 12, 1, 0, 0, 0, tzinfo=dt.timezone.utc)
T0 = int(WINDOW_START_UTC.timestamp())
T1 = int(WINDOW_END_UTC.timestamp())

USD_SCALE = 1e30


def gql_post(url: str, query: str, retries: int = 5, timeout: int = 30) -> dict[str, Any]:
    payload = json.dumps({"query": query}).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    for attempt in range(retries):
        req = urllib.request.Request(url, data=payload, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                if "errors" in body:
                    raise RuntimeError(f"GraphQL errors: {body['errors']}")
                return body["data"]
        except Exception as exc:
            if attempt == retries - 1:
                raise
            sleep_s = min(2 ** attempt, 15)
            print(f"  [retry {attempt+1}/{retries}] {exc} -> sleeping {sleep_s}s", flush=True)
            time.sleep(sleep_s)
    raise RuntimeError("Unreachable")


def fetch_paginated_by_id(
    url: str,
    entity: str,
    fields: list[str],
    where_clause: str = "",
    page_size: int = 1000,
    label: str = "",
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    last_id: str | None = None
    field_str = " ".join(fields)
    while True:
        conds = []
        if where_clause:
            conds.append(where_clause)
        if last_id is not None:
            escaped = last_id.replace('"', '\\"')
            conds.append(f'id_gt: "{escaped}"')
        where_str = f"where: {{{', '.join(conds)}}}, " if conds else ""
        query = f"{{ {entity}({where_str}orderBy: id_ASC, limit: {page_size}) {{ {field_str} }} }}"
        batch = gql_post(url, query)[entity]
        if not batch:
            break
        rows.extend(batch)
        last_id = batch[-1]["id"]
        if len(rows) % 20000 == 0 or len(batch) < page_size:
            print(f"  [{label or entity}] fetched {len(rows):,} rows...", flush=True)
        if len(batch) < page_size:
            break
    return rows


def fetch_by_id_in(
    url: str,
    entity: str,
    fields: list[str],
    ids: list[str],
    batch_size: int = 400,
    label: str = "",
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    field_str = " ".join(fields)
    unique_ids = sorted(set(ids))
    for i in range(0, len(unique_ids), batch_size):
        chunk = unique_ids[i : i + batch_size]
        id_list = ", ".join(f'"{x}"' for x in chunk)
        query = f"{{ {entity}(where: {{id_in: [{id_list}]}}, limit: {batch_size}) {{ {field_str} }} }}"
        batch = gql_post(url, query)[entity]
        rows.extend(batch)
        if (i // batch_size) % 10 == 0 or i + batch_size >= len(unique_ids):
            print(f"  [{label or entity}] matched {len(rows):,} / {min(i+batch_size, len(unique_ids)):,} of {len(unique_ids):,} IDs", flush=True)
    return rows


def decode_referral_code(hex_code: str | None) -> str:
    if not hex_code or not isinstance(hex_code, str) or not hex_code.startswith("0x"):
        return ""
    try:
        raw = bytes.fromhex(hex_code[2:]).rstrip(b"\x00")
        return raw.decode("utf-8", errors="replace").strip()
    except Exception:
        return hex_code[:18]


def scale_usd(series: pd.Series) -> pd.Series:
    return series.astype(float) / USD_SCALE


def save_or_skip(path: Path, fn) -> pd.DataFrame:
    if path.exists():
        df = pd.read_parquet(path)
        print(f"[CACHE] {path.name}: {len(df):,} rows", flush=True)
        return df
    df = fn()
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)
    print(f"[SAVED] {path.name}: {len(df):,} rows", flush=True)
    return df


def fetch_daily_protocol_panel(chain: str, url: str) -> pd.DataFrame:
    vol = fetch_paginated_by_id(
        url,
        "volumeInfos",
        ["id", "timestamp", "volumeUsd", "marginVolumeUsd", "swapVolumeUsd", "depositVolumeUsd", "withdrawalVolumeUsd"],
        where_clause='period_eq: "1d"',
        label=f"{chain}_volume_1d",
    )
    pf = fetch_paginated_by_id(
        url,
        "positionFeesInfoWithPeriods",
        ["id", "timestamp", "totalPositionFeeUsd", "totalPositionFeeUsdForPool", "totalBorrowingFeeUsd", "totalLiquidationFeeUsd"],
        where_clause='period_eq: "1d"',
        label=f"{chain}_pos_fees_1d",
    )
    sf = fetch_paginated_by_id(
        url,
        "swapFeesInfoWithPeriods",
        ["id", "timestamp", "totalFeeReceiverUsd", "totalFeeUsdForPool"],
        where_clause='period_eq: "1d"',
        label=f"{chain}_swap_fees_1d",
    )
    df_v = pd.DataFrame(vol)
    for c in ["volumeUsd", "marginVolumeUsd", "swapVolumeUsd", "depositVolumeUsd", "withdrawalVolumeUsd"]:
        df_v[c] = scale_usd(df_v[c])
    df_v["timestamp"] = df_v["timestamp"].astype(int)

    df_pf = pd.DataFrame(pf)
    for c in ["totalPositionFeeUsd", "totalPositionFeeUsdForPool", "totalBorrowingFeeUsd", "totalLiquidationFeeUsd"]:
        df_pf[c] = scale_usd(df_pf[c])
    df_pf["timestamp"] = df_pf["timestamp"].astype(int)

    df_sf = pd.DataFrame(sf)
    for c in ["totalFeeReceiverUsd", "totalFeeUsdForPool"]:
        df_sf[c] = scale_usd(df_sf[c])
    df_sf["timestamp"] = df_sf["timestamp"].astype(int)

    df = df_v.drop(columns=["id"]).merge(
        df_pf.drop(columns=["id"]), on="timestamp", how="outer"
    ).merge(
        df_sf.drop(columns=["id"]), on="timestamp", how="outer"
    )
    df["chain"] = chain
    df["date_utc"] = pd.to_datetime(df["timestamp"], unit="s", utc=True).dt.strftime("%Y-%m-%d")
    df = df.sort_values("timestamp").reset_index(drop=True)
    return df


def fetch_arb_price_daily() -> pd.DataFrame:
    """Fetch real daily ARBUSDT close prices from Binance public data API (2023-08 to 2025-01)."""
    rows = []
    start_ms = int(dt.datetime(2023, 8, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    end_ms = int(dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    cur = start_ms
    while cur < end_ms:
        url = f"https://data-api.binance.vision/api/v3/klines?symbol=ARBUSDT&interval=1d&startTime={cur}&endTime={end_ms}&limit=1000"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            batch = json.loads(r.read().decode("utf-8"))
        if not batch:
            break
        for k in batch:
            rows.append({
                "date_utc": dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).strftime("%Y-%m-%d"),
                "arb_close_usd": float(k[4]),
            })
        cur = batch[-1][0] + 86400 * 1000
        if len(batch) < 1000:
            break
    return pd.DataFrame(rows).drop_duplicates("date_utc").sort_values("date_utc").reset_index(drop=True)


def main() -> None:
    print("=== GMX v2 Real On-Chain Data Ingestion ===", flush=True)
    print(f"Referral Census Window (UTC): {WINDOW_START_UTC.date()} to {(WINDOW_END_UTC - dt.timedelta(days=1)).date()}", flush=True)

    # 1. Full-history Daily Protocol Panel (Arbitrum + Avalanche) for Natural-Experiment DiD
    save_or_skip(RAW_DIR / "arb_protocol_daily.parquet", lambda: fetch_daily_protocol_panel("arbitrum", ARB_URL))
    save_or_skip(RAW_DIR / "avax_protocol_daily.parquet", lambda: fetch_daily_protocol_panel("avalanche", AVAX_URL))

    # 2. Real ARBUSDT daily prices for STIP / LTIPP USD cost valuation
    save_or_skip(RAW_DIR / "arb_price_daily.parquet", fetch_arb_price_daily)

    # 3. 180-day Arbitrum Affiliate Referral Trade Stats (100% census)
    where_win = f"timestamp_gte: {T0}, timestamp_lt: {T1}"
    df_aff = save_or_skip(
        RAW_DIR / "arb_affiliate_hourly.parquet",
        lambda: pd.DataFrame(
            fetch_paginated_by_id(
                ARB_URL,
                "affiliateReferralTradeStatsByHours",
                ["id", "affiliate", "timestamp", "volumeUsd", "tradesCount", "rebatesUsd"],
                where_clause=where_win,
                label="arb_affiliate_hourly",
            )
        ).assign(
            volume_usd=lambda d: scale_usd(d["volumeUsd"]),
            rebates_usd=lambda d: scale_usd(d["rebatesUsd"]),
            trades_count=lambda d: d["tradesCount"].astype(int),
            timestamp=lambda d: d["timestamp"].astype(int),
        )[["id", "affiliate", "timestamp", "volume_usd", "trades_count", "rebates_usd"]],
    )

    # 4. 180-day Arbitrum Trader Referral Trade Stats (100% census)
    df_trd = save_or_skip(
        RAW_DIR / "arb_trader_hourly.parquet",
        lambda: pd.DataFrame(
            fetch_paginated_by_id(
                ARB_URL,
                "traderReferralTradeStatsByHours",
                ["id", "trader", "timestamp", "volumeUsd", "discountsUsd", "affiliateRewardsUsd"],
                where_clause=where_win,
                label="arb_trader_hourly",
            )
        ).assign(
            volume_usd=lambda d: scale_usd(d["volumeUsd"]),
            discounts_usd=lambda d: scale_usd(d["discountsUsd"]),
            affiliate_rewards_usd=lambda d: scale_usd(d["affiliateRewardsUsd"]),
            timestamp=lambda d: d["timestamp"].astype(int),
        )[["id", "trader", "timestamp", "volume_usd", "discounts_usd", "affiliate_rewards_usd"]],
    )

    # 5. 180-day Arbitrum Affiliate Trader Funnel Stats (gained / graduated / lost / net)
    save_or_skip(
        RAW_DIR / "arb_affiliate_trader_hourly.parquet",
        lambda: pd.DataFrame(
            fetch_paginated_by_id(
                ARB_URL,
                "affiliateTraderStatsByHours",
                ["id", "affiliate", "timestamp", "tradersGained", "tradersGraduated", "tradersLost", "tradersNet"],
                where_clause=where_win,
                label="arb_affiliate_trader_hourly",
            )
        ).assign(
            timestamp=lambda d: d["timestamp"].astype(int),
            traders_gained=lambda d: d["tradersGained"].astype(int),
            traders_graduated=lambda d: d["tradersGraduated"].astype(int),
            traders_lost=lambda d: d["tradersLost"].astype(int),
            traders_net=lambda d: d["tradersNet"].astype(int),
        )[["id", "affiliate", "timestamp", "traders_gained", "traders_graduated", "traders_lost", "traders_net"]],
    )

    # 6. 180-day First Referral Bindings (Acquisition Funnel Top-of-Funnel)
    df_first = save_or_skip(
        RAW_DIR / "arb_first_referrals.parquet",
        lambda: pd.DataFrame(
            fetch_paginated_by_id(
                ARB_URL,
                "traderFirstReferrals",
                ["id", "trader", "referralCode", "timestamp"],
                where_clause=where_win,
                label="arb_first_referrals",
            )
        ).assign(
            timestamp=lambda d: d["timestamp"].astype(int),
            referral_code_decoded=lambda d: d["referralCode"].map(decode_referral_code),
        )[["id", "trader", "referralCode", "referral_code_decoded", "timestamp"]].rename(
            columns={"referralCode": "referral_code"}
        ),
    )

    # 7. All Referrer Tiers on Arbitrum
    save_or_skip(
        RAW_DIR / "arb_referrer_tiers.parquet",
        lambda: pd.DataFrame(
            fetch_paginated_by_id(ARB_URL, "referrerTiers", ["id", "tierId"], label="arb_referrer_tiers")
        ).rename(columns={"id": "affiliate", "tierId": "tier_id"}),
    )

    # 8. Exact Trader -> (Affiliate, ReferralCode) mapping for all active referred traders in window
    active_traders = df_trd["trader"].unique().tolist()
    print(f"Fetching exact traderReferrals for {len(active_traders):,} active referred traders...", flush=True)
    save_or_skip(
        RAW_DIR / "arb_trader_referrals.parquet",
        lambda: pd.DataFrame(
            fetch_by_id_in(
                ARB_URL,
                "traderReferrals",
                ["id", "referralCode", "affiliate", "updatedAtTimestamp"],
                active_traders,
                label="arb_trader_referrals",
            )
        ).assign(
            referral_code_decoded=lambda d: d["referralCode"].map(decode_referral_code),
            updated_at_ts=lambda d: d["updatedAtTimestamp"].astype(int),
        ).rename(columns={"id": "trader", "referralCode": "referral_code"})[
            ["trader", "affiliate", "referral_code", "referral_code_decoded", "updated_at_ts"]
        ],
    )

    # 9. Exact ReferralCode -> Owner mapping for all codes bound in window
    bound_codes = df_first["referral_code"].dropna().unique().tolist()
    print(f"Fetching referralCodeOwners for {len(bound_codes):,} bound codes...", flush=True)
    save_or_skip(
        RAW_DIR / "arb_referral_code_owners.parquet",
        lambda: pd.DataFrame(
            fetch_by_id_in(
                ARB_URL,
                "referralCodeOwners",
                ["id", "owner", "updatedAtTimestamp"],
                bound_codes,
                label="arb_referral_code_owners",
            )
        ).assign(
            referral_code_decoded=lambda d: d["id"].map(decode_referral_code),
            updated_at_ts=lambda d: d["updatedAtTimestamp"].astype(int),
        ).rename(columns={"id": "referral_code"})[
            ["referral_code", "referral_code_decoded", "owner", "updated_at_ts"]
        ],
    )

    # Write ingestion manifest
    manifest = {
        "ingested_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "endpoints": {"arbitrum": ARB_URL, "avalanche": AVAX_URL, "arb_price": "data-api.binance.vision"},
        "referral_census_window_utc": [WINDOW_START_UTC.isoformat(), WINDOW_END_UTC.isoformat()],
        "files": {
            p.name: len(pd.read_parquet(p)) for p in sorted(RAW_DIR.glob("*.parquet"))
        },
    }
    (RAW_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("=== Ingestion Complete ===", flush=True)
    print(json.dumps(manifest["files"], indent=2), flush=True)


if __name__ == "__main__":
    main()
