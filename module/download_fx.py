from __future__ import annotations

import json
import os
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = PROJECT_ROOT / "data"
RAW_DIR = DATA_ROOT / "raw" / "fred"
OUTPUT_DIR = DATA_ROOT / "fx"
CATALOG_DIR = DATA_ROOT / "catalog"
LOG_DIR = DATA_ROOT / "logs"

START_DATE = "2020-01-01"
END_DATE = date.today().isoformat()
SLEEP_SECONDS = 0.2
FRED_BASE = "https://api.stlouisfed.org/fred"


for path in [RAW_DIR, OUTPUT_DIR, CATALOG_DIR, LOG_DIR]:
    path.mkdir(parents=True, exist_ok=True)


CATEGORY_ZH = {
    "fx": "外匯",
}

METRIC_ZH = {
    "value": "數值",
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


# category = fx
# subcategory examples:
# - usd_major
# - usd_asia
# - usd_emerging
# - broad_usd_index
FX_CATALOG: List[Dict[str, str]] = [
    # ===== Broad USD index =====
    {
        "series_id": "DTWEXBGS",
        "name": "Trade Weighted U.S. Dollar Index: Broad",
        "subcategory": "broad_usd_index",
        "country": "United States",
        "region": "Global",
        "provider": "fred",
        "base_currency": "USD",
        "quote_currency": "BROAD",
    },
    {
        "series_id": "DTWEXAFEGS",
        "name": "Trade Weighted U.S. Dollar Index: Advanced Foreign Economies",
        "subcategory": "broad_usd_index",
        "country": "United States",
        "region": "Global",
        "provider": "fred",
        "base_currency": "USD",
        "quote_currency": "AFE",
    },
    {
        "series_id": "DTWEXEMEGS",
        "name": "Trade Weighted U.S. Dollar Index: Emerging Market Economies",
        "subcategory": "broad_usd_index",
        "country": "United States",
        "region": "Global",
        "provider": "fred",
        "base_currency": "USD",
        "quote_currency": "EME",
    },

    # ===== USD major =====
    {
        "series_id": "DEXUSEU",
        "name": "U.S. / Euro Foreign Exchange Rate",
        "subcategory": "usd_major",
        "country": "Euro Area",
        "region": "Europe",
        "provider": "fred",
        "base_currency": "USD",
        "quote_currency": "EUR",
    },
    {
        "series_id": "DEXJPUS",
        "name": "Japanese Yen to U.S. Dollar Exchange Rate",
        "subcategory": "usd_major",
        "country": "Japan",
        "region": "Asia",
        "provider": "fred",
        "base_currency": "JPY",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXUSUK",
        "name": "U.S. / U.K. Foreign Exchange Rate",
        "subcategory": "usd_major",
        "country": "United Kingdom",
        "region": "Europe",
        "provider": "fred",
        "base_currency": "USD",
        "quote_currency": "GBP",
    },
    {
        "series_id": "DEXSZUS",
        "name": "Swiss Franc to U.S. Dollar Exchange Rate",
        "subcategory": "usd_major",
        "country": "Switzerland",
        "region": "Europe",
        "provider": "fred",
        "base_currency": "CHF",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXCAUS",
        "name": "Canadian Dollar to U.S. Dollar Exchange Rate",
        "subcategory": "usd_major",
        "country": "Canada",
        "region": "North America",
        "provider": "fred",
        "base_currency": "CAD",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXUSAL",
        "name": "U.S. / Australian Dollar Foreign Exchange Rate",
        "subcategory": "usd_major",
        "country": "Australia",
        "region": "Oceania",
        "provider": "fred",
        "base_currency": "USD",
        "quote_currency": "AUD",
    },
    {
        "series_id": "DEXUSNZ",
        "name": "U.S. / New Zealand Dollar Foreign Exchange Rate",
        "subcategory": "usd_major",
        "country": "New Zealand",
        "region": "Oceania",
        "provider": "fred",
        "base_currency": "USD",
        "quote_currency": "NZD",
    },
    {
        "series_id": "DEXNOUS",
        "name": "Norwegian Krone to U.S. Dollar Exchange Rate",
        "subcategory": "usd_major",
        "country": "Norway",
        "region": "Europe",
        "provider": "fred",
        "base_currency": "NOK",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXSDUS",
        "name": "Swedish Krona to U.S. Dollar Exchange Rate",
        "subcategory": "usd_major",
        "country": "Sweden",
        "region": "Europe",
        "provider": "fred",
        "base_currency": "SEK",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXDNUS",
        "name": "Danish Krone to U.S. Dollar Exchange Rate",
        "subcategory": "usd_major",
        "country": "Denmark",
        "region": "Europe",
        "provider": "fred",
        "base_currency": "DKK",
        "quote_currency": "USD",
    },

    # ===== USD Asia =====
    {
        "series_id": "DEXCHUS",
        "name": "Chinese Yuan to U.S. Dollar Exchange Rate",
        "subcategory": "usd_asia",
        "country": "China",
        "region": "Asia",
        "provider": "fred",
        "base_currency": "CNY",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXKOUS",
        "name": "South Korean Won to U.S. Dollar Exchange Rate",
        "subcategory": "usd_asia",
        "country": "South Korea",
        "region": "Asia",
        "provider": "fred",
        "base_currency": "KRW",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXTAUS",
        "name": "New Taiwan Dollar to U.S. Dollar Exchange Rate",
        "subcategory": "usd_asia",
        "country": "Taiwan",
        "region": "Asia",
        "provider": "fred",
        "base_currency": "TWD",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXSIUS",
        "name": "Singapore Dollar to U.S. Dollar Exchange Rate",
        "subcategory": "usd_asia",
        "country": "Singapore",
        "region": "Asia",
        "provider": "fred",
        "base_currency": "SGD",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXINUS",
        "name": "Indian Rupee to U.S. Dollar Exchange Rate",
        "subcategory": "usd_asia",
        "country": "India",
        "region": "Asia",
        "provider": "fred",
        "base_currency": "INR",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXMAUS",
        "name": "Malaysian Ringgit to U.S. Dollar Exchange Rate",
        "subcategory": "usd_asia",
        "country": "Malaysia",
        "region": "Asia",
        "provider": "fred",
        "base_currency": "MYR",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXTHUS",
        "name": "Thai Baht to U.S. Dollar Exchange Rate",
        "subcategory": "usd_asia",
        "country": "Thailand",
        "region": "Asia",
        "provider": "fred",
        "base_currency": "THB",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXHKUS",
        "name": "Hong Kong Dollar to U.S. Dollar Exchange Rate",
        "subcategory": "usd_asia",
        "country": "Hong Kong",
        "region": "Asia",
        "provider": "fred",
        "base_currency": "HKD",
        "quote_currency": "USD",
    },

    # ===== USD Emerging =====
    {
        "series_id": "DEXBZUS",
        "name": "Brazilian Real to U.S. Dollar Exchange Rate",
        "subcategory": "usd_emerging",
        "country": "Brazil",
        "region": "Latin America",
        "provider": "fred",
        "base_currency": "BRL",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXMXUS",
        "name": "Mexican Peso to U.S. Dollar Exchange Rate",
        "subcategory": "usd_emerging",
        "country": "Mexico",
        "region": "Latin America",
        "provider": "fred",
        "base_currency": "MXN",
        "quote_currency": "USD",
    },
    {
        "series_id": "DEXSFUS",
        "name": "South African Rand to U.S. Dollar Exchange Rate",
        "subcategory": "usd_emerging",
        "country": "South Africa",
        "region": "Africa",
        "provider": "fred",
        "base_currency": "ZAR",
        "quote_currency": "USD",
    },
    {
        "series_id": "CCUSMA02TRM618N",
        "name": "Turkish Lira to U.S. Dollar Exchange Rate",
        "subcategory": "usd_emerging",
        "country": "Turkey",
        "region": "Middle East",
        "provider": "fred",
        "base_currency": "TRY",
        "quote_currency": "USD",
    },
    {
        "series_id": "ARGCCUSMA02STM",
        "name": "Argentine Peso to U.S. Dollar Exchange Rate",
        "subcategory": "usd_emerging",
        "country": "Argentina",
        "region": "Latin America",
        "provider": "fred",
        "base_currency": "ARS",
        "quote_currency": "USD",
    },
    {
        "series_id": "CCUSMA02CLM618N",
        "name": "Chilean Peso to U.S. Dollar Exchange Rate",
        "subcategory": "usd_emerging",
        "country": "Chile",
        "region": "Latin America",
        "provider": "fred",
        "base_currency": "CLP",
        "quote_currency": "USD",
    },
    {
        "series_id": "COLCCUSMA02STM",
        "name": "Colombian Peso to U.S. Dollar Exchange Rate",
        "subcategory": "usd_emerging",
        "country": "Colombia",
        "region": "Latin America",
        "provider": "fred",
        "base_currency": "COP",
        "quote_currency": "USD",
    },
    {
        "series_id": "XRNCUSPEA618NRUG",
        "name": "Peruvian Sol to U.S. Dollar Exchange Rate",
        "subcategory": "usd_emerging",
        "country": "Peru",
        "region": "Latin America",
        "provider": "fred",
        "base_currency": "PEN",
        "quote_currency": "USD",
    },
]


def _load_env() -> None:
    env_path = PROJECT_ROOT / "setting" / ".env"
    if load_dotenv is not None and env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)


def _require_fred_key() -> str:
    _load_env()
    key = str(os.getenv("FRED_API_KEY", "")).strip() or str(os.getenv("FRED_KEY", "")).strip()
    if not key:
        raise RuntimeError("Missing required key: FRED_API_KEY")
    return key


def _safe_name(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in str(value).strip())
    return cleaned.strip("._") or "data_file"


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value).strip()


def _normalize_obs_time(value: Any) -> str:
    text = _normalize_text(value).replace("/", "-")
    if len(text) == 7:
        return f"{text}-01"
    if len(text) == 4:
        return f"{text}-01-01"
    return text


def _to_float(value: Any) -> Optional[float]:
    try:
        text = str(value).strip()
        if text in {"", ".", "nan", "None"}:
            return None
        return float(text)
    except Exception:
        return None


def _write_csv(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _build_raw_output_frame(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["provider", "dataset", "series_id", "obs_time", "value", "extra_json"])
    cols = ["provider", "dataset", "series_id", "obs_time", "value", "extra_json"]
    return df[cols].copy()


def _build_standardized_output_frame(df: pd.DataFrame) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for item in df.to_dict("records"):
        english_name = _normalize_text(item.get("series_name") or item.get("series_id"))
        series_id = _normalize_text(item.get("series_id"))
        rows.append(
            {
                "中文指標": f"{CATEGORY_ZH['fx']}｜{english_name}｜{METRIC_ZH['value']}",
                "英文指標": english_name,
                "資料類別": "fx",
                "子分類": _normalize_text(item.get("subcategory")),
                "資料來源": _normalize_text(item.get("provider")),
                "資料集": _normalize_text(item.get("dataset")),
                "代碼": series_id,
                "日期": _normalize_obs_time(item.get("obs_time")),
                "欄位": "value",
                "數值": _to_float(item.get("value")),
                "頻率": _normalize_text(item.get("freq")),
                "單位": _normalize_text(item.get("unit")),
                "國家": _normalize_text(item.get("country")),
                "地區": _normalize_text(item.get("region")),
                "來源網址": _normalize_text(item.get("source_url")) or f"https://fred.stlouisfed.org/series/{series_id}",
                "額外資訊": _normalize_text(item.get("extra_json")),
            }
        )
    return pd.DataFrame(rows, columns=STANDARD_COLUMNS)


def _fred_get(endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
    payload = {
        "api_key": _require_fred_key(),
        "file_type": "json",
        **params,
    }
    response = requests.get(f"{FRED_BASE}/{endpoint}", params=payload, timeout=40)
    response.raise_for_status()
    return response.json()


def _fetch_series_metadata(series_id: str) -> Dict[str, Any]:
    payload = _fred_get("series", {"series_id": series_id})
    series_rows = payload.get("seriess", []) or []
    return series_rows[0] if series_rows else {}


def _fetch_base_series(series_id: str) -> tuple[pd.DataFrame, Dict[str, Any]]:
    metadata = _fetch_series_metadata(series_id)
    payload = _fred_get(
        "series/observations",
        {
            "series_id": series_id,
            "observation_start": START_DATE,
            "observation_end": END_DATE,
        },
    )

    rows: List[Dict[str, Any]] = []
    for item in payload.get("observations", []) or []:
        value = _to_float(item.get("value"))
        if value is None:
            continue
        rows.append(
            {
                "obs_time": _normalize_obs_time(item.get("date")),
                "value": value,
                "extra_json": json.dumps(
                    {
                        "series_meta": metadata,
                        "observation": item,
                    },
                    ensure_ascii=False,
                ),
            }
        )

    df = pd.DataFrame(rows, columns=["obs_time", "value", "extra_json"])
    if df.empty:
        return df, metadata

    df["obs_time"] = pd.to_datetime(df["obs_time"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.dropna(subset=["obs_time"]).sort_values("obs_time").reset_index(drop=True)
    return df, metadata


def _fetch_series_observations(series_id: str, meta: Dict[str, str]) -> pd.DataFrame:
    base_df, metadata = _fetch_base_series(series_id)
    if base_df.empty:
        return pd.DataFrame()

    out = base_df.copy()
    out["provider"] = "fred"
    out["dataset"] = "fred"
    out["series_id"] = series_id
    out["series_name"] = _normalize_text(metadata.get("title") or meta.get("name"))
    out["freq"] = _normalize_text(metadata.get("frequency_short") or metadata.get("frequency"))
    out["category"] = "fx"
    out["subcategory"] = meta.get("subcategory", "")
    out["unit"] = _normalize_text(metadata.get("units_short") or metadata.get("units"))
    out["country"] = meta.get("country", "")
    out["region"] = meta.get("region", "")
    out["base_currency"] = meta.get("base_currency", "")
    out["quote_currency"] = meta.get("quote_currency", "")
    out["source_url"] = f"https://fred.stlouisfed.org/series/{series_id}"
    out["extra_json"] = out["extra_json"].apply(
        lambda text: json.dumps(
            {
                "catalog_meta": meta,
                **json.loads(text),
            },
            ensure_ascii=False,
        )
    )

    out = out[
        [
            "provider",
            "dataset",
            "series_id",
            "series_name",
            "obs_time",
            "value",
            "freq",
            "category",
            "subcategory",
            "unit",
            "country",
            "region",
            "base_currency",
            "quote_currency",
            "source_url",
            "extra_json",
        ]
    ]
    return out


def save_catalog() -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []

    for item in FX_CATALOG:
        try:
            metadata = _fetch_series_metadata(item["series_id"])
        except Exception:
            metadata = {}

        rows.append(
            {
                "series_id": item["series_id"],
                "name": item["name"],
                "subcategory": item["subcategory"],
                "country": item["country"],
                "region": item["region"],
                "provider": item["provider"],
                "base_currency": item["base_currency"],
                "quote_currency": item["quote_currency"],
                "frequency": _normalize_text(metadata.get("frequency_short") or metadata.get("frequency")),
                "unit": _normalize_text(metadata.get("units_short") or metadata.get("units")),
                "source_url": f"https://fred.stlouisfed.org/series/{item['series_id']}",
            }
        )
        time.sleep(0.05)

    df = pd.DataFrame(rows)
    df = df.sort_values(["subcategory", "country", "series_id"]).reset_index(drop=True)
    out_path = CATALOG_DIR / "fx_catalog.csv"
    _write_csv(df, out_path)
    print(f"[OK] catalog saved: {out_path}")
    return df


def main() -> None:
    catalog_df = save_catalog()
    download_log: List[Dict[str, Any]] = []

    for meta in FX_CATALOG:
        series_id = meta["series_id"]
        name = meta["name"]
        print(f"[DOWNLOADING] {series_id} | {name}")

        try:
            out_df = _fetch_series_observations(series_id, meta)
            raw_path = RAW_DIR / f"{_safe_name(series_id)}.csv"
            final_path = OUTPUT_DIR / f"fred_{_safe_name(series_id)}.csv"

            if out_df.empty:
                print(f"[WARN] no data: {series_id}")
                download_log.append(
                    {
                        "series_id": series_id,
                        "name": name,
                        "subcategory": meta["subcategory"],
                        "status": "no_data",
                        "rows": 0,
                        "raw_path": str(raw_path),
                        "output_path": str(final_path),
                        "error": "",
                    }
                )
                time.sleep(SLEEP_SECONDS)
                continue

            raw_df = _build_raw_output_frame(out_df)
            final_df = _build_standardized_output_frame(out_df)

            _write_csv(raw_df, raw_path)
            _write_csv(final_df, final_path)

            download_log.append(
                {
                    "series_id": series_id,
                    "name": name,
                    "subcategory": meta["subcategory"],
                    "status": "success",
                    "rows": len(final_df),
                    "raw_path": str(raw_path),
                    "output_path": str(final_path),
                    "error": "",
                }
            )
            print(f"[OK] saved: {final_path} | rows={len(final_df)}")
            time.sleep(SLEEP_SECONDS)

        except Exception as exc:
            print(f"[ERROR] {series_id}: {exc}")
            download_log.append(
                {
                    "series_id": series_id,
                    "name": name,
                    "subcategory": meta["subcategory"],
                    "status": "error",
                    "rows": 0,
                    "raw_path": "",
                    "output_path": "",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
            time.sleep(SLEEP_SECONDS)

    log_df = pd.DataFrame(download_log)
    log_path = LOG_DIR / "fx_download_log.csv"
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
