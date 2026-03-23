from __future__ import annotations

import json
import math
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import requests


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = PROJECT_ROOT / "data"

RAW_DIR = DATA_ROOT / "raw"
CATALOG_DIR = DATA_ROOT / "catalog"
LOG_DIR = DATA_ROOT / "logs"
OUTPUT_DIR = DATA_ROOT / "crypto"

START_DATE = "2020-01-01"
END_DATE = date.today().isoformat()
SLEEP_SECONDS = 0.2

BINANCE_SPOT_BASE = "https://api.binance.com"
BINANCE_FUTURES_BASE = "https://fapi.binance.com"
COINMETRICS_BASE = "https://community-api.coinmetrics.io/v4"

# DefiLlama public endpoints commonly used in practice.
# If they change later, only these base URLs need adjustment.
DEFILLAMA_TVL_BASE = "https://api.llama.fi"
DEFILLAMA_STABLECOIN_BASE = "https://stablecoins.llama.fi"

for path in [RAW_DIR, CATALOG_DIR, LOG_DIR, OUTPUT_DIR]:
    path.mkdir(parents=True, exist_ok=True)

for path in [
    RAW_DIR / "binance",
    RAW_DIR / "coinmetrics",
    RAW_DIR / "defillama",
]:
    path.mkdir(parents=True, exist_ok=True)


CATEGORY_ZH = "加密貨幣"
METRIC_ZH = {
    "open": "開盤價",
    "high": "最高價",
    "low": "最低價",
    "close": "收盤價",
    "volume": "成交量",
    "quote_asset_volume": "報價成交量",
    "number_of_trades": "成交筆數",
    "taker_buy_base_volume": "主動買入基礎成交量",
    "taker_buy_quote_volume": "主動買入報價成交量",
    "price_change_pct_1d": "單日漲跌幅",
    "funding_rate_last": "資金費率_收盤",
    "funding_rate_mean": "資金費率_平均",
    "funding_rate_min": "資金費率_最低",
    "funding_rate_max": "資金費率_最高",
    "funding_count": "資金費率筆數",
    "mark_price_last": "標記價格_收盤",
    "open_interest": "未平倉量",
    "open_interest_value": "未平倉名目值",
    "cmc_circulating_supply": "流通供給量",
    "latest_mark_price_snapshot": "最新標記價格快照",
    "latest_index_price_snapshot": "最新指數價格快照",
    "latest_funding_rate_snapshot": "最新資金費率快照",
    "interest_rate_snapshot": "利率快照",
    "active_addresses": "活躍地址數",
    "tx_count": "交易筆數",
    "usdt_global_supply_proxy": "穩定幣供給代理值",
    "tvl_usd": "總鎖倉價值",
}

METRIC_UNIT = {
    "open": "price",
    "high": "price",
    "low": "price",
    "close": "price",
    "volume": "amount",
    "quote_asset_volume": "amount",
    "number_of_trades": "count",
    "taker_buy_base_volume": "amount",
    "taker_buy_quote_volume": "amount",
    "price_change_pct_1d": "percent",
    "funding_rate_last": "rate",
    "funding_rate_mean": "rate",
    "funding_rate_min": "rate",
    "funding_rate_max": "rate",
    "funding_count": "count",
    "mark_price_last": "price",
    "open_interest": "contracts",
    "open_interest_value": "usd",
    "cmc_circulating_supply": "amount",
    "latest_mark_price_snapshot": "price",
    "latest_index_price_snapshot": "price",
    "latest_funding_rate_snapshot": "rate",
    "interest_rate_snapshot": "rate",
    "active_addresses": "count",
    "tx_count": "count",
    "usdt_global_supply_proxy": "usd",
    "tvl_usd": "usd",
}

STANDARD_COLUMNS = [
    "中文指標",
    "英文指標",
    "資料類別",
    "子分類",
    "資料來源",
    "資料集",
    "代碼",
    "日期",
    "欄位",
    "數值",
    "頻率",
    "單位",
    "國家",
    "地區",
    "來源網址",
    "額外資訊",
]


CRYPTO_PRICE_CATALOG: List[Dict[str, str]] = [
    {
        "symbol": "BTCUSDT",
        "asset": "BTC",
        "name": "Bitcoin",
        "quote_currency": "USDT",
        "provider": "binance",
        "subcategory": "price_ohlcv",
        "region": "Global",
        "country": "Global",
    },
    {
        "symbol": "ETHUSDT",
        "asset": "ETH",
        "name": "Ethereum",
        "quote_currency": "USDT",
        "provider": "binance",
        "subcategory": "price_ohlcv",
        "region": "Global",
        "country": "Global",
    },
]

CRYPTO_DERIVATIVES_CATALOG: List[Dict[str, str]] = [
    {
        "symbol": "BTCUSDT",
        "asset": "BTC",
        "name": "Bitcoin Perpetual",
        "provider": "binance_futures",
        "subcategory": "derivatives",
        "metric_group": "funding_and_open_interest",
        "region": "Global",
        "country": "Global",
    },
    {
        "symbol": "ETHUSDT",
        "asset": "ETH",
        "name": "Ethereum Perpetual",
        "provider": "binance_futures",
        "subcategory": "derivatives",
        "metric_group": "funding_and_open_interest",
        "region": "Global",
        "country": "Global",
    },
]

CRYPTO_ONCHAIN_CATALOG: List[Dict[str, str]] = [
    {
        "asset": "btc",
        "display_asset": "BTC",
        "name": "Bitcoin",
        "provider": "coinmetrics_community",
        "subcategory": "onchain",
        "metric_ids": "AdrActCnt,TxCnt",
        "region": "Global",
        "country": "Global",
    },
    {
        "asset": "eth",
        "display_asset": "ETH",
        "name": "Ethereum",
        "provider": "coinmetrics_community",
        "subcategory": "onchain",
        "metric_ids": "AdrActCnt,TxCnt",
        "region": "Global",
        "country": "Global",
    },
]

CRYPTO_STABLECOIN_CATALOG: List[Dict[str, str]] = [
    {
        "stablecoin_id": "tether",
        "symbol": "USDT",
        "name": "Tether USD",
        "provider": "defillama",
        "subcategory": "stablecoin",
        "metric_group": "supply",
        "region": "Global",
        "country": "Global",
    }
]

CRYPTO_DEFI_CATALOG: List[Dict[str, str]] = [
    {
        "chain": "Ethereum",
        "asset": "ETH",
        "name": "Ethereum Chain TVL",
        "provider": "defillama",
        "subcategory": "defi",
        "metric_group": "chain_tvl",
        "region": "Global",
        "country": "Global",
    },
    {
        "chain": "Bitcoin",
        "asset": "BTC",
        "name": "Bitcoin Chain TVL",
        "provider": "defillama",
        "subcategory": "defi",
        "metric_group": "chain_tvl",
        "region": "Global",
        "country": "Global",
    },
]


def _safe_name(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in str(value).strip())
    return cleaned.strip("._") or "data_file"


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value).strip()


def _to_float(value: Any) -> Optional[float]:
    try:
        if value is None:
            return None
        text = str(value).strip()
        if text in {"", ".", "nan", "None", "null"}:
            return None
        return float(text)
    except Exception:
        return None


def _write_csv(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _build_standardized_metric_frame(
    raw_df: pd.DataFrame,
    *,
    subcategory: str,
    provider: str,
    dataset: str,
    code: str,
    english_name: str,
    freq: str,
    country: str,
    region: str,
    source_url: str,
    metric_columns: List[str],
    extra_meta: Dict[str, Any],
) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for item in raw_df.to_dict("records"):
        obs_time = _normalize_text(item.get("obs_time"))
        for metric_name in metric_columns:
            value = _to_float(item.get(metric_name))
            if value is None:
                continue
            rows.append(
                {
                    "中文指標": f"{CATEGORY_ZH}｜{english_name}｜{METRIC_ZH.get(metric_name, metric_name)}",
                    "英文指標": f"{english_name} {metric_name}",
                    "資料類別": "crypto",
                    "子分類": subcategory,
                    "資料來源": provider,
                    "資料集": dataset,
                    "代碼": code,
                    "日期": obs_time,
                    "欄位": metric_name,
                    "數值": value,
                    "頻率": freq,
                    "單位": METRIC_UNIT.get(metric_name, ""),
                    "國家": country,
                    "地區": region,
                    "來源網址": source_url,
                    "額外資訊": json.dumps({**extra_meta, "obs_time": obs_time}, ensure_ascii=False),
                }
            )
    return pd.DataFrame(rows, columns=STANDARD_COLUMNS)


def _request_json(url: str, params: Optional[Dict[str, Any]] = None, timeout: int = 40) -> Any:
    response = requests.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json()


def _date_to_ms(date_str: str) -> int:
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


def _ms_to_date(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def _iso_to_date(value: str) -> str:
    return pd.to_datetime(value, utc=True, errors="coerce").strftime("%Y-%m-%d")


def save_catalog() -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []

    for item in CRYPTO_PRICE_CATALOG:
        rows.append(
            {
                "id": item["symbol"],
                "name": item["name"],
                "provider": item["provider"],
                "category": "crypto",
                "subcategory": item["subcategory"],
                "metric_group": "ohlcv_daily",
                "asset": item["asset"],
                "country": item["country"],
                "region": item["region"],
            }
        )

    for item in CRYPTO_DERIVATIVES_CATALOG:
        rows.append(
            {
                "id": item["symbol"],
                "name": item["name"],
                "provider": item["provider"],
                "category": "crypto",
                "subcategory": item["subcategory"],
                "metric_group": item["metric_group"],
                "asset": item["asset"],
                "country": item["country"],
                "region": item["region"],
            }
        )

    for item in CRYPTO_ONCHAIN_CATALOG:
        rows.append(
            {
                "id": item["asset"],
                "name": item["name"],
                "provider": item["provider"],
                "category": "crypto",
                "subcategory": item["subcategory"],
                "metric_group": item["metric_ids"],
                "asset": item["display_asset"],
                "country": item["country"],
                "region": item["region"],
            }
        )

    for item in CRYPTO_STABLECOIN_CATALOG:
        rows.append(
            {
                "id": item["stablecoin_id"],
                "name": item["name"],
                "provider": item["provider"],
                "category": "crypto",
                "subcategory": item["subcategory"],
                "metric_group": item["metric_group"],
                "asset": item["symbol"],
                "country": item["country"],
                "region": item["region"],
            }
        )

    for item in CRYPTO_DEFI_CATALOG:
        rows.append(
            {
                "id": item["chain"],
                "name": item["name"],
                "provider": item["provider"],
                "category": "crypto",
                "subcategory": item["subcategory"],
                "metric_group": item["metric_group"],
                "asset": item["asset"],
                "country": item["country"],
                "region": item["region"],
            }
        )

    df = pd.DataFrame(rows).sort_values(["subcategory", "asset", "id"]).reset_index(drop=True)
    out_path = CATALOG_DIR / "crypto_catalog.csv"
    _write_csv(df, out_path)
    print(f"[OK] catalog saved: {out_path}")
    return df


# =========================================================
# 1) PRICE / OHLCV
# =========================================================
def _fetch_binance_spot_daily_klines(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    start_ms = _date_to_ms(start_date)
    end_ms = _date_to_ms(end_date) + 24 * 60 * 60 * 1000 - 1

    all_rows: List[List[Any]] = []
    current = start_ms

    while current <= end_ms:
        payload = _request_json(
            f"{BINANCE_SPOT_BASE}/api/v3/klines",
            params={
                "symbol": symbol,
                "interval": "1d",
                "startTime": current,
                "endTime": end_ms,
                "limit": 1000,
            },
        )

        if not payload:
            break

        all_rows.extend(payload)
        last_open_time = int(payload[-1][0])

        if last_open_time <= current:
            break

        current = last_open_time + 24 * 60 * 60 * 1000
        time.sleep(SLEEP_SECONDS)

    if not all_rows:
        return pd.DataFrame()

    rows: List[Dict[str, Any]] = []
    for item in all_rows:
        rows.append(
            {
                "obs_time": _ms_to_date(int(item[0])),
                "open": _to_float(item[1]),
                "high": _to_float(item[2]),
                "low": _to_float(item[3]),
                "close": _to_float(item[4]),
                "volume": _to_float(item[5]),
                "close_time": _ms_to_date(int(item[6])),
                "quote_asset_volume": _to_float(item[7]),
                "number_of_trades": int(item[8]),
                "taker_buy_base_volume": _to_float(item[9]),
                "taker_buy_quote_volume": _to_float(item[10]),
            }
        )

    df = pd.DataFrame(rows).drop_duplicates(subset=["obs_time"]).sort_values("obs_time").reset_index(drop=True)
    df["price_change_pct_1d"] = df["close"].pct_change() * 100.0
    return df


def _build_price_output_frame(raw_df: pd.DataFrame, meta: Dict[str, str]) -> pd.DataFrame:
    return _build_standardized_metric_frame(
        raw_df,
        subcategory="price_ohlcv",
        provider="binance",
        dataset="binance_spot",
        code=meta["symbol"],
        english_name=meta["name"],
        freq="1d",
        country=meta["country"],
        region=meta["region"],
        source_url=f"{BINANCE_SPOT_BASE}/api/v3/klines?symbol={meta['symbol']}&interval=1d",
        metric_columns=[
            "open",
            "high",
            "low",
            "close",
            "volume",
            "quote_asset_volume",
            "number_of_trades",
            "taker_buy_base_volume",
            "taker_buy_quote_volume",
            "price_change_pct_1d",
        ],
        extra_meta=meta,
    )


# =========================================================
# 2) DERIVATIVES
# =========================================================
def _fetch_binance_funding_history(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    start_ms = _date_to_ms(start_date)
    end_ms = _date_to_ms(end_date) + 24 * 60 * 60 * 1000 - 1

    all_rows: List[Dict[str, Any]] = []
    current = start_ms

    while current <= end_ms:
        payload = _request_json(
            f"{BINANCE_FUTURES_BASE}/fapi/v1/fundingRate",
            params={
                "symbol": symbol,
                "startTime": current,
                "endTime": end_ms,
                "limit": 1000,
            },
        )

        if not payload:
            break

        all_rows.extend(payload)
        last_funding_time = int(payload[-1]["fundingTime"])

        if last_funding_time <= current:
            break

        current = last_funding_time + 1
        time.sleep(SLEEP_SECONDS)

    if not all_rows:
        return pd.DataFrame()

    rows: List[Dict[str, Any]] = []
    for item in all_rows:
        ts = int(item["fundingTime"])
        rows.append(
            {
                "obs_time": _ms_to_date(ts),
                "timestamp_ms": ts,
                "funding_rate": _to_float(item.get("fundingRate")),
                "mark_price": _to_float(item.get("markPrice")),
            }
        )

    df = pd.DataFrame(rows).sort_values("timestamp_ms").reset_index(drop=True)
    daily = (
        df.groupby("obs_time", as_index=False)
        .agg(
            funding_rate_last=("funding_rate", "last"),
            funding_rate_mean=("funding_rate", "mean"),
            funding_rate_min=("funding_rate", "min"),
            funding_rate_max=("funding_rate", "max"),
            mark_price_last=("mark_price", "last"),
            funding_count=("funding_rate", "count"),
        )
    )
    return daily


def _fetch_binance_open_interest_hist(symbol: str) -> pd.DataFrame:
    # Binance docs: latest 1 month only.
    payload = _request_json(
        f"{BINANCE_FUTURES_BASE}/futures/data/openInterestHist",
        params={
            "symbol": symbol,
            "period": "1d",
            "limit": 500,
        },
    )

    if not payload:
        return pd.DataFrame()

    rows: List[Dict[str, Any]] = []
    for item in payload:
        ts = int(item["timestamp"])
        rows.append(
            {
                "obs_time": _ms_to_date(ts),
                "open_interest": _to_float(item.get("sumOpenInterest")),
                "open_interest_value": _to_float(item.get("sumOpenInterestValue")),
                "cmc_circulating_supply": _to_float(item.get("CMCCirculatingSupply")),
            }
        )

    df = pd.DataFrame(rows).drop_duplicates(subset=["obs_time"]).sort_values("obs_time").reset_index(drop=True)
    return df


def _fetch_binance_mark_price_snapshot(symbol: str) -> Dict[str, Any]:
    payload = _request_json(
        f"{BINANCE_FUTURES_BASE}/fapi/v1/premiumIndex",
        params={"symbol": symbol},
    )
    return {
        "snapshot_time": _ms_to_date(int(payload.get("time", 0))) if payload.get("time") else "",
        "latest_mark_price": _to_float(payload.get("markPrice")),
        "latest_index_price": _to_float(payload.get("indexPrice")),
        "latest_funding_rate": _to_float(payload.get("lastFundingRate")),
        "interest_rate": _to_float(payload.get("interestRate")),
        "next_funding_time": _ms_to_date(int(payload.get("nextFundingTime", 0))) if payload.get("nextFundingTime") else "",
    }


def _build_derivatives_output_frame(
    funding_df: pd.DataFrame,
    oi_df: pd.DataFrame,
    mark_snapshot: Dict[str, Any],
    meta: Dict[str, str],
) -> pd.DataFrame:
    if funding_df.empty and oi_df.empty:
        return pd.DataFrame()

    if funding_df.empty:
        df = oi_df.copy()
    elif oi_df.empty:
        df = funding_df.copy()
    else:
        df = pd.merge(funding_df, oi_df, on="obs_time", how="outer")

    df = df.sort_values("obs_time").reset_index(drop=True)
    df["latest_mark_price_snapshot"] = mark_snapshot.get("latest_mark_price")
    df["latest_index_price_snapshot"] = mark_snapshot.get("latest_index_price")
    df["latest_funding_rate_snapshot"] = mark_snapshot.get("latest_funding_rate")
    df["interest_rate_snapshot"] = mark_snapshot.get("interest_rate")
    return _build_standardized_metric_frame(
        df,
        subcategory="derivatives",
        provider="binance_futures",
        dataset="binance_usdm",
        code=meta["symbol"],
        english_name=meta["name"],
        freq="1d",
        country=meta["country"],
        region=meta["region"],
        source_url=f"{BINANCE_FUTURES_BASE}/fapi/v1/fundingRate?symbol={meta['symbol']}",
        metric_columns=[
            "funding_rate_last",
            "funding_rate_mean",
            "funding_rate_min",
            "funding_rate_max",
            "funding_count",
            "mark_price_last",
            "open_interest",
            "open_interest_value",
            "cmc_circulating_supply",
            "latest_mark_price_snapshot",
            "latest_index_price_snapshot",
            "latest_funding_rate_snapshot",
            "interest_rate_snapshot",
        ],
        extra_meta={**meta, **mark_snapshot},
    )


# =========================================================
# 3) ONCHAIN
# =========================================================
def _fetch_coinmetrics_asset_metrics(asset: str, metrics: str, start_date: str, end_date: str) -> pd.DataFrame:
    payload = _request_json(
        f"{COINMETRICS_BASE}/timeseries/asset-metrics",
        params={
            "assets": asset,
            "metrics": metrics,
            "frequency": "1d",
            "start_time": start_date,
            "end_time": end_date,
            "page_size": 10000,
        },
        timeout=60,
    )

    rows = payload.get("data", []) or []
    if not rows:
        return pd.DataFrame()

    parsed: List[Dict[str, Any]] = []
    for item in rows:
        parsed.append(
            {
                "obs_time": _iso_to_date(item.get("time")),
                "active_addresses": _to_float(item.get("AdrActCnt")),
                "tx_count": _to_float(item.get("TxCnt")),
            }
        )

    df = pd.DataFrame(parsed).drop_duplicates(subset=["obs_time"]).sort_values("obs_time").reset_index(drop=True)
    return df


def _build_onchain_output_frame(raw_df: pd.DataFrame, meta: Dict[str, str]) -> pd.DataFrame:
    return _build_standardized_metric_frame(
        raw_df,
        subcategory="onchain",
        provider="coinmetrics_community",
        dataset="coinmetrics_asset_metrics",
        code=meta["asset"],
        english_name=meta["name"],
        freq="1d",
        country=meta["country"],
        region=meta["region"],
        source_url=(
            f"{COINMETRICS_BASE}/timeseries/asset-metrics?assets={meta['asset']}"
            f"&metrics={meta['metric_ids']}&frequency=1d"
        ),
        metric_columns=["active_addresses", "tx_count"],
        extra_meta=meta,
    )


# =========================================================
# 4) STABLECOIN
# =========================================================
def _fetch_defillama_usdt_supply(stablecoin_id: str) -> pd.DataFrame:
    detail = _request_json(f"{DEFILLAMA_STABLECOIN_BASE}/stablecoin/{stablecoin_id}")
    current_total = None
    if isinstance(detail, dict):
        current_total = (
            ((detail.get("circulating") or {}).get("peggedUSD"))
            if isinstance(detail.get("circulating"), dict)
            else None
        )

    # all chains chart. We will filter chain totals later from chain-level charts if needed.
    chart_all = _request_json(f"{DEFILLAMA_STABLECOIN_BASE}/stablecoincharts/all")
    rows: List[Dict[str, Any]] = []
    for item in chart_all if isinstance(chart_all, list) else []:
        total_circulating = item.get("totalCirculating") or {}
        rows.append(
            {
                "obs_time": datetime.fromtimestamp(int(item["date"]), tz=timezone.utc).strftime("%Y-%m-%d"),
                "usdt_global_supply_proxy": _to_float(total_circulating.get("peggedUSD")),
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        if current_total is None:
            return pd.DataFrame()
        today_df = pd.DataFrame(
            [{"obs_time": END_DATE, "usdt_global_supply_proxy": _to_float(current_total)}]
        )
        return today_df

    df = df.sort_values("obs_time").reset_index(drop=True)
    return df


def _build_stablecoin_output_frame(raw_df: pd.DataFrame, meta: Dict[str, str]) -> pd.DataFrame:
    return _build_standardized_metric_frame(
        raw_df,
        subcategory="stablecoin",
        provider="defillama",
        dataset="defillama_stablecoin",
        code=meta["stablecoin_id"],
        english_name=meta["name"],
        freq="1d",
        country=meta["country"],
        region=meta["region"],
        source_url=f"{DEFILLAMA_STABLECOIN_BASE}/stablecoin/{meta['stablecoin_id']}",
        metric_columns=["usdt_global_supply_proxy"],
        extra_meta=meta,
    )


# =========================================================
# 5) DEFI / TVL
# =========================================================
def _fetch_defillama_chain_tvl(chain: str) -> pd.DataFrame:
    payload = _request_json(f"{DEFILLAMA_TVL_BASE}/v2/historicalChainTvl/{chain}", timeout=90)
    if not payload or not isinstance(payload, list):
        return pd.DataFrame()

    rows: List[Dict[str, Any]] = []
    for item in payload:
        rows.append(
            {
                "obs_time": datetime.fromtimestamp(int(item["date"]), tz=timezone.utc).strftime("%Y-%m-%d"),
                "tvl_usd": _to_float(item.get("tvl")),
            }
        )

    df = pd.DataFrame(rows).dropna(subset=["obs_time"]).sort_values("obs_time").reset_index(drop=True)
    df = df[df["obs_time"] >= START_DATE].reset_index(drop=True)
    return df


def _build_defi_output_frame(raw_df: pd.DataFrame, meta: Dict[str, str]) -> pd.DataFrame:
    return _build_standardized_metric_frame(
        raw_df,
        subcategory="defi",
        provider="defillama",
        dataset="defillama_chain_tvl",
        code=meta["chain"],
        english_name=meta["name"],
        freq="1d",
        country=meta["country"],
        region=meta["region"],
        source_url=f"{DEFILLAMA_TVL_BASE}/v2/historicalChainTvl/{meta['chain']}",
        metric_columns=["tvl_usd"],
        extra_meta=meta,
    )


def main() -> None:
    catalog_df = save_catalog()
    download_log: List[Dict[str, Any]] = []

    # -----------------------------------------------------
    # price_ohlcv
    # -----------------------------------------------------
    for meta in CRYPTO_PRICE_CATALOG:
        key = meta["symbol"]
        print(f"[DOWNLOADING][price_ohlcv] {key}")
        try:
            raw_df = _fetch_binance_spot_daily_klines(meta["symbol"], START_DATE, END_DATE)
            raw_path = RAW_DIR / "binance" / f"{_safe_name(key)}_spot_1d.csv"
            final_path = OUTPUT_DIR / f"binance_{_safe_name(key)}.csv"

            if raw_df.empty:
                print(f"[WARN] no data: {key}")
                download_log.append(
                    {
                        "item_id": key,
                        "subcategory": "price_ohlcv",
                        "status": "no_data",
                        "rows": 0,
                        "raw_path": str(raw_path),
                        "output_path": str(final_path),
                        "error": "",
                    }
                )
                continue

            out_df = _build_price_output_frame(raw_df, meta)
            _write_csv(raw_df, raw_path)
            _write_csv(out_df, final_path)

            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "price_ohlcv",
                    "status": "success",
                    "rows": len(out_df),
                    "raw_path": str(raw_path),
                    "output_path": str(final_path),
                    "error": "",
                }
            )
            print(f"[OK] saved: {final_path} | rows={len(out_df)}")
            time.sleep(SLEEP_SECONDS)

        except Exception as exc:
            print(f"[ERROR] {key}: {exc}")
            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "price_ohlcv",
                    "status": "error",
                    "rows": 0,
                    "raw_path": "",
                    "output_path": "",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    # -----------------------------------------------------
    # derivatives
    # -----------------------------------------------------
    oi_hist_start = max(
        datetime.strptime(START_DATE, "%Y-%m-%d").date(),
        date.today() - timedelta(days=31),
    ).strftime("%Y-%m-%d")

    for meta in CRYPTO_DERIVATIVES_CATALOG:
        key = meta["symbol"]
        print(f"[DOWNLOADING][derivatives] {key}")
        try:
            funding_df = _fetch_binance_funding_history(meta["symbol"], START_DATE, END_DATE)
            oi_df = _fetch_binance_open_interest_hist(meta["symbol"])
            mark_snapshot = _fetch_binance_mark_price_snapshot(meta["symbol"])

            raw_path_funding = RAW_DIR / "binance" / f"{_safe_name(key)}_funding.csv"
            raw_path_oi = RAW_DIR / "binance" / f"{_safe_name(key)}_open_interest.csv"
            final_path = OUTPUT_DIR / f"binance_futures_{_safe_name(key)}.csv"

            if funding_df.empty and oi_df.empty:
                print(f"[WARN] no data: {key}")
                download_log.append(
                    {
                        "item_id": key,
                        "subcategory": "derivatives",
                        "status": "no_data",
                        "rows": 0,
                        "raw_path": str(raw_path_funding),
                        "output_path": str(final_path),
                        "error": "",
                    }
                )
                continue

            out_df = _build_derivatives_output_frame(funding_df, oi_df, mark_snapshot, meta)

            if not funding_df.empty:
                _write_csv(funding_df, raw_path_funding)
            if not oi_df.empty:
                _write_csv(oi_df, raw_path_oi)
            _write_csv(out_df, final_path)

            note = ""
            if oi_hist_start > START_DATE:
                note = f"openInterestHist limited by Binance to about 1 month, actual OI start={oi_hist_start}"

            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "derivatives",
                    "status": "success",
                    "rows": len(out_df),
                    "raw_path": str(raw_path_funding),
                    "output_path": str(final_path),
                    "error": note,
                }
            )
            print(f"[OK] saved: {final_path} | rows={len(out_df)}")
            time.sleep(SLEEP_SECONDS)

        except Exception as exc:
            print(f"[ERROR] {key}: {exc}")
            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "derivatives",
                    "status": "error",
                    "rows": 0,
                    "raw_path": "",
                    "output_path": "",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    # -----------------------------------------------------
    # onchain
    # -----------------------------------------------------
    for meta in CRYPTO_ONCHAIN_CATALOG:
        key = meta["asset"]
        print(f"[DOWNLOADING][onchain] {key}")
        try:
            raw_df = _fetch_coinmetrics_asset_metrics(
                asset=meta["asset"],
                metrics=meta["metric_ids"],
                start_date=START_DATE,
                end_date=END_DATE,
            )
            raw_path = RAW_DIR / "coinmetrics" / f"{_safe_name(key)}_asset_metrics.csv"
            final_path = OUTPUT_DIR / f"coinmetrics_{_safe_name(key)}.csv"

            if raw_df.empty:
                print(f"[WARN] no data: {key}")
                download_log.append(
                    {
                        "item_id": key,
                        "subcategory": "onchain",
                        "status": "no_data",
                        "rows": 0,
                        "raw_path": str(raw_path),
                        "output_path": str(final_path),
                        "error": "",
                    }
                )
                continue

            out_df = _build_onchain_output_frame(raw_df, meta)
            _write_csv(raw_df, raw_path)
            _write_csv(out_df, final_path)

            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "onchain",
                    "status": "success",
                    "rows": len(out_df),
                    "raw_path": str(raw_path),
                    "output_path": str(final_path),
                    "error": "",
                }
            )
            print(f"[OK] saved: {final_path} | rows={len(out_df)}")
            time.sleep(SLEEP_SECONDS)

        except Exception as exc:
            print(f"[ERROR] {key}: {exc}")
            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "onchain",
                    "status": "error",
                    "rows": 0,
                    "raw_path": "",
                    "output_path": "",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    # -----------------------------------------------------
    # stablecoin
    # -----------------------------------------------------
    for meta in CRYPTO_STABLECOIN_CATALOG:
        key = meta["stablecoin_id"]
        print(f"[DOWNLOADING][stablecoin] {key}")
        try:
            raw_df = _fetch_defillama_usdt_supply(meta["stablecoin_id"])
            raw_path = RAW_DIR / "defillama" / f"{_safe_name(key)}_supply.csv"
            final_path = OUTPUT_DIR / f"defillama_{_safe_name(key)}.csv"

            if raw_df.empty:
                print(f"[WARN] no data: {key}")
                download_log.append(
                    {
                        "item_id": key,
                        "subcategory": "stablecoin",
                        "status": "no_data",
                        "rows": 0,
                        "raw_path": str(raw_path),
                        "output_path": str(final_path),
                        "error": "",
                    }
                )
                continue

            out_df = _build_stablecoin_output_frame(raw_df, meta)
            _write_csv(raw_df, raw_path)
            _write_csv(out_df, final_path)

            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "stablecoin",
                    "status": "success",
                    "rows": len(out_df),
                    "raw_path": str(raw_path),
                    "output_path": str(final_path),
                    "error": "stablecoincharts/all is broad market history; field kept as usdt_global_supply_proxy",
                }
            )
            print(f"[OK] saved: {final_path} | rows={len(out_df)}")
            time.sleep(SLEEP_SECONDS)

        except Exception as exc:
            print(f"[ERROR] {key}: {exc}")
            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "stablecoin",
                    "status": "error",
                    "rows": 0,
                    "raw_path": "",
                    "output_path": "",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    # -----------------------------------------------------
    # defi
    # -----------------------------------------------------
    for meta in CRYPTO_DEFI_CATALOG:
        key = meta["chain"]
        print(f"[DOWNLOADING][defi] {key}")
        try:
            raw_df = _fetch_defillama_chain_tvl(meta["chain"])
            raw_path = RAW_DIR / "defillama" / f"{_safe_name(key)}_chain_tvl.csv"
            final_path = OUTPUT_DIR / f"defillama_{_safe_name(key)}.csv"

            if raw_df.empty:
                print(f"[WARN] no data: {key}")
                download_log.append(
                    {
                        "item_id": key,
                        "subcategory": "defi",
                        "status": "no_data",
                        "rows": 0,
                        "raw_path": str(raw_path),
                        "output_path": str(final_path),
                        "error": "",
                    }
                )
                continue

            out_df = _build_defi_output_frame(raw_df, meta)
            _write_csv(raw_df, raw_path)
            _write_csv(out_df, final_path)

            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "defi",
                    "status": "success",
                    "rows": len(out_df),
                    "raw_path": str(raw_path),
                    "output_path": str(final_path),
                    "error": "",
                }
            )
            print(f"[OK] saved: {final_path} | rows={len(out_df)}")
            time.sleep(SLEEP_SECONDS)

        except Exception as exc:
            print(f"[ERROR] {key}: {exc}")
            download_log.append(
                {
                    "item_id": key,
                    "subcategory": "defi",
                    "status": "error",
                    "rows": 0,
                    "raw_path": "",
                    "output_path": "",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    log_df = pd.DataFrame(download_log)
    log_path = LOG_DIR / "crypto_download_log.csv"
    _write_csv(log_df, log_path)
    print(f"[OK] download log saved: {log_path}")

    success_count = int((log_df["status"] == "success").sum()) if not log_df.empty else 0
    no_data_count = int((log_df["status"] == "no_data").sum()) if not log_df.empty else 0
    error_count = int((log_df["status"] == "error").sum()) if not log_df.empty else 0

    print("\n===== SUMMARY =====")
    print(f"catalog_count={len(catalog_df)}")
    print(f"success_count={success_count}")
    print(f"no_data_count={no_data_count}")
    print(f"error_count={error_count}")
    print(f"window_start={START_DATE}")
    print(f"window_end={END_DATE}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted by user.")
        sys.exit(130)
