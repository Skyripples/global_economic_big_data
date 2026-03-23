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
OUTPUT_DIR = DATA_ROOT / "commodities"
CATALOG_DIR = DATA_ROOT / "catalog"
LOG_DIR = DATA_ROOT / "logs"

START_DATE = "2020-01-01"
END_DATE = date.today().isoformat()
SLEEP_SECONDS = 0.2
FRED_BASE = "https://api.stlouisfed.org/fred"


for path in [RAW_DIR, OUTPUT_DIR, CATALOG_DIR, LOG_DIR]:
    path.mkdir(parents=True, exist_ok=True)


CATEGORY_ZH = {
    "commodities": "商品",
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


# category = commodities
# subcategory examples:
# - energy
# - precious_metals
# - industrial_metals
# - agriculture
# - fertilizer
COMMODITIES_CATALOG: List[Dict[str, str]] = [
    # ===== Energy =====
    {
        "series_id": "DCOILWTICO",
        "name": "Crude Oil Prices: West Texas Intermediate (WTI)",
        "subcategory": "energy",
        "country": "United States",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "WTI",
    },
    {
        "series_id": "DCOILBRENTEU",
        "name": "Crude Oil Prices: Brent Europe",
        "subcategory": "energy",
        "country": "Europe",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "BRENT",
    },
    {
        "series_id": "DHHNGSP",
        "name": "Henry Hub Natural Gas Spot Price",
        "subcategory": "energy",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
        "commodity_code": "NATGAS_HH",
    },
    {
        "series_id": "DPROPANEMBTX",
        "name": "Mont Belvieu Propane Spot Price",
        "subcategory": "energy",
        "country": "United States",
        "region": "North America",
        "provider": "fred",
        "commodity_code": "PROPANE",
    },

    # ===== Precious Metals =====
    {
        "series_id": "NASDAQQGLDI",
        "name": "Gold Price Proxy Index",
        "subcategory": "precious_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "GOLD",
    },
    {
        "series_id": "NASDAQQSLVO",
        "name": "Silver Price Proxy Index",
        "subcategory": "precious_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "SILVER",
    },
    {
        "series_id": "IP7110",
        "name": "Platinum Price Proxy Index",
        "subcategory": "precious_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "PLATINUM",
    },
    {
        "series_id": "PALLFNFINDEXM",
        "name": "Global Price of Palladium",
        "subcategory": "precious_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "PALLADIUM",
    },

    # ===== Industrial Metals =====
    {
        "series_id": "PCOPPUSDM",
        "name": "Global Price of Copper",
        "subcategory": "industrial_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "COPPER",
    },
    {
        "series_id": "PALUMUSDM",
        "name": "Global Price of Aluminum",
        "subcategory": "industrial_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "ALUMINUM",
    },
    {
        "series_id": "PNICKUSDM",
        "name": "Global Price of Nickel",
        "subcategory": "industrial_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "NICKEL",
    },
    {
        "series_id": "PLEADUSDM",
        "name": "Global Price of Lead",
        "subcategory": "industrial_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "LEAD",
    },
    {
        "series_id": "PTINUSDM",
        "name": "Global Price of Tin",
        "subcategory": "industrial_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "TIN",
    },
    {
        "series_id": "PZINCUSDM",
        "name": "Global Price of Zinc",
        "subcategory": "industrial_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "ZINC",
    },
    {
        "series_id": "PIORECRUSDM",
        "name": "Global Price of Iron Ore",
        "subcategory": "industrial_metals",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "IRON_ORE",
    },

    # ===== Agriculture =====
    {
        "series_id": "PWHEAMTUSDM",
        "name": "Global Price of Wheat",
        "subcategory": "agriculture",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "WHEAT",
    },
    {
        "series_id": "PMAIZMTUSDM",
        "name": "Global Price of Maize (Corn)",
        "subcategory": "agriculture",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "CORN",
    },
    {
        "series_id": "PSOYBUSDM",
        "name": "Global Price of Soybeans",
        "subcategory": "agriculture",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "SOYBEAN",
    },
    {
        "series_id": "PRICENPQUSDM",
        "name": "Global Price of Rice",
        "subcategory": "agriculture",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "RICE",
    },
    {
        "series_id": "PSUGAISAUSDM",
        "name": "Global Price of Sugar, ISA Daily Price",
        "subcategory": "agriculture",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "SUGAR",
    },
    {
        "series_id": "PCOFFOTMUSDM",
        "name": "Global Price of Coffee, Other Mild Arabicas",
        "subcategory": "agriculture",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "COFFEE",
    },
    {
        "series_id": "PTEAUSDM",
        "name": "Global Price of Tea, Kenyan",
        "subcategory": "agriculture",
        "country": "Kenya",
        "region": "Africa",
        "provider": "fred",
        "commodity_code": "TEA",
    },
    {
        "series_id": "PWOOLFUSDM",
        "name": "Global Price of Wool, Fine",
        "subcategory": "agriculture",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "WOOL",
    },
    {
        "series_id": "PRUBBUSDM",
        "name": "Global Price of Rubber",
        "subcategory": "agriculture",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "RUBBER",
    },
    {
        "series_id": "PCOTTINDUSDM",
        "name": "Global Price of Cotton",
        "subcategory": "agriculture",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "COTTON",
    },
    {
        "series_id": "PLOGOREUSDM",
        "name": "Global Price of Logs, Cameroon",
        "subcategory": "agriculture",
        "country": "Cameroon",
        "region": "Africa",
        "provider": "fred",
        "commodity_code": "LOGS",
    },
    {
        "series_id": "PSAWMALUSDM",
        "name": "Global Price of Sawnwood, Malaysian",
        "subcategory": "agriculture",
        "country": "Malaysia",
        "region": "Asia",
        "provider": "fred",
        "commodity_code": "SAWNWOOD",
    },

    # ===== Fertilizer / input materials =====
    {
        "series_id": "WPU0652",
        "name": "Fertilizer Materials Price Proxy",
        "subcategory": "fertilizer",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "FERTILIZER",
    },
    {
        "series_id": "PCU212391212391",
        "name": "Potash Price Proxy",
        "subcategory": "fertilizer",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "POTASH",
    },
    {
        "series_id": "PCU325312325312A",
        "name": "Diammonium Phosphate Price Proxy",
        "subcategory": "fertilizer",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "DAP",
    },
    {
        "series_id": "PCU325312325312",
        "name": "Phosphate Rock Price Proxy",
        "subcategory": "fertilizer",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "PHOSPHATE_ROCK",
    },
    {
        "series_id": "WPU0652013A",
        "name": "Urea Price Proxy",
        "subcategory": "fertilizer",
        "country": "Global",
        "region": "Global",
        "provider": "fred",
        "commodity_code": "UREA",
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
                "中文指標": f"{CATEGORY_ZH['commodities']}｜{english_name}｜{METRIC_ZH['value']}",
                "英文指標": english_name,
                "資料類別": "commodities",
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
    out["category"] = "commodities"
    out["subcategory"] = meta.get("subcategory", "")
    out["unit"] = _normalize_text(metadata.get("units_short") or metadata.get("units"))
    out["country"] = meta.get("country", "")
    out["region"] = meta.get("region", "")
    out["commodity_code"] = meta.get("commodity_code", "")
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
            "commodity_code",
            "source_url",
            "extra_json",
        ]
    ]
    return out


def save_catalog() -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []

    for item in COMMODITIES_CATALOG:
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
                "commodity_code": item["commodity_code"],
                "frequency": _normalize_text(metadata.get("frequency_short") or metadata.get("frequency")),
                "unit": _normalize_text(metadata.get("units_short") or metadata.get("units")),
                "source_url": f"https://fred.stlouisfed.org/series/{item['series_id']}",
            }
        )
        time.sleep(0.05)

    df = pd.DataFrame(rows)
    df = df.sort_values(["subcategory", "country", "series_id"]).reset_index(drop=True)
    out_path = CATALOG_DIR / "commodities_catalog.csv"
    _write_csv(df, out_path)
    print(f"[OK] catalog saved: {out_path}")
    return df


def main() -> None:
    catalog_df = save_catalog()
    download_log: List[Dict[str, Any]] = []

    for meta in COMMODITIES_CATALOG:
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
    log_path = LOG_DIR / "commodities_download_log.csv"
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
