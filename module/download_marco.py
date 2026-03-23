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
OUTPUT_DIR = DATA_ROOT / "macro"
CATALOG_DIR = DATA_ROOT / "catalog"
LOG_DIR = DATA_ROOT / "logs"

START_DATE = "2020-01-01"
END_DATE = date.today().isoformat()
SLEEP_SECONDS = 0.2
FRED_BASE = "https://api.stlouisfed.org/fred"


for path in [RAW_DIR, OUTPUT_DIR, CATALOG_DIR, LOG_DIR]:
    path.mkdir(parents=True, exist_ok=True)


CATEGORY_ZH = {
    "macro": "總體",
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


MACRO_CATALOG: List[Dict[str, str]] = [
    {
        "series_id": "CPIAUCSL",
        "name": "Consumer Price Index for All Urban Consumers: All Items",
        "subcategory": "inflation",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
    },
    {
        "series_id": "PCEPI",
        "name": "Personal Consumption Expenditures: Chain-type Price Index",
        "subcategory": "inflation",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
    },
    {
        "series_id": "M2SL",
        "name": "M2 Money Supply",
        "subcategory": "liquidity",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
    },
    {
        "series_id": "WALCL",
        "name": "Assets: Total Assets: Total Assets (Less Eliminations from Consolidation)",
        "subcategory": "liquidity",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
    },
    {
        "series_id": "UNRATE",
        "name": "Unemployment Rate",
        "subcategory": "labor",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
    },
    {
        "series_id": "PAYEMS",
        "name": "All Employees, Total Nonfarm",
        "subcategory": "labor",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
    },
    {
        "series_id": "GDPC1",
        "name": "Real Gross Domestic Product",
        "subcategory": "growth",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
    },
    {
        "series_id": "INDPRO",
        "name": "Industrial Production: Total Index",
        "subcategory": "growth",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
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
                "中文指標": f"{CATEGORY_ZH['macro']}｜{english_name}｜{METRIC_ZH['value']}",
                "英文指標": english_name,
                "資料類別": "macro",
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


def _fetch_series_observations(series_id: str, meta: Dict[str, str]) -> pd.DataFrame:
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
                "provider": "fred",
                "dataset": "fred",
                "series_id": series_id,
                "series_name": _normalize_text(metadata.get("title") or meta.get("name")),
                "obs_time": _normalize_obs_time(item.get("date")),
                "value": value,
                "freq": _normalize_text(metadata.get("frequency_short") or metadata.get("frequency")),
                "category": "macro",
                "subcategory": meta.get("subcategory", ""),
                "unit": _normalize_text(metadata.get("units_short") or metadata.get("units")),
                "country": meta.get("country", ""),
                "region": meta.get("region", ""),
                "source_url": f"https://fred.stlouisfed.org/series/{series_id}",
                "extra_json": json.dumps(
                    {
                        "catalog_meta": meta,
                        "series_meta": metadata,
                        "observation": item,
                    },
                    ensure_ascii=False,
                ),
            }
        )

    df = pd.DataFrame(
        rows,
        columns=[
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
            "source_url",
            "extra_json",
        ],
    )

    if df.empty:
        return df

    df["obs_time"] = pd.to_datetime(df["obs_time"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.dropna(subset=["obs_time"]).sort_values("obs_time").reset_index(drop=True)
    return df


def save_catalog() -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []

    for item in MACRO_CATALOG:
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
                "frequency": _normalize_text(metadata.get("frequency_short") or metadata.get("frequency")),
                "unit": _normalize_text(metadata.get("units_short") or metadata.get("units")),
                "source_url": f"https://fred.stlouisfed.org/series/{item['series_id']}",
            }
        )
        time.sleep(0.05)

    df = pd.DataFrame(rows)
    df = df.sort_values(["subcategory", "country", "series_id"]).reset_index(drop=True)
    out_path = CATALOG_DIR / "macro_catalog.csv"
    _write_csv(df, out_path)
    print(f"[OK] catalog saved: {out_path}")
    return df


def main() -> None:
    catalog_df = save_catalog()
    download_log: List[Dict[str, Any]] = []

    for meta in MACRO_CATALOG:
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
    log_path = LOG_DIR / "macro_download_log.csv"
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
