from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import requests


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
WORLD_BANK_BASE = "https://api.worldbank.org/v2"


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value).strip()


def _normalize_obs_time(value: Any) -> str:
    text = _normalize_text(value).replace("/", "-")
    if len(text) == 4:
        return f"{text}-01-01"
    if len(text) == 7:
        return f"{text}-01"
    return text


def _to_float(value: Any) -> Optional[float]:
    try:
        text = str(value).strip()
        if text in {"", ".", "nan", "None"}:
            return None
        return float(text)
    except Exception:
        return None


def _safe_name(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in str(value).strip())
    return cleaned.strip("._") or "data_file"


def _write_csv(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path


def _normalize_frame(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "provider",
        "dataset",
        "series_id",
        "obs_time",
        "release_time",
        "vintage_time",
        "value",
        "unit",
        "freq",
        "category",
        "subcategory",
        "country",
        "region",
        "extra_json",
    ]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    out = df.copy()
    for col in columns:
        if col not in out.columns:
            out[col] = None if col == "value" else ""
    out = out[columns].copy()
    for col in columns:
        if col == "value":
            out[col] = out[col].apply(_to_float)
        elif col == "obs_time":
            out[col] = out[col].apply(_normalize_obs_time)
        else:
            out[col] = out[col].apply(_normalize_text)
    return out.reset_index(drop=True)


def _fetch_worldbank_observations(series_id: str, country: str, mrv: Optional[int]) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    page = 1
    pages = 1
    params: Dict[str, Any] = {"format": "json", "per_page": 20000, "page": 1}
    if mrv is not None:
        params["mrv"] = int(mrv)

    while page <= pages:
        params["page"] = page
        response = requests.get(
            f"{WORLD_BANK_BASE}/country/{country}/indicator/{series_id}",
            params=params,
            timeout=40,
            headers={"User-Agent": "global-data-download/1.0"},
        )
        response.raise_for_status()
        payload = response.json()
        meta = payload[0]
        items = payload[1] if len(payload) > 1 else []
        pages = int(meta.get("pages", 1))

        for item in items:
            country_obj = item.get("country", {}) or {}
            rows.append(
                {
                    "provider": "worldbank",
                    "dataset": "",
                    "series_id": series_id,
                    "obs_time": item.get("date"),
                    "release_time": "",
                    "vintage_time": "",
                    "value": item.get("value"),
                    "unit": item.get("unit"),
                    "freq": "",
                    "category": "",
                    "subcategory": "",
                    "country": country_obj.get("id") or country_obj.get("value"),
                    "region": "",
                    "extra_json": item,
                }
            )
        page += 1

    return _normalize_frame(pd.DataFrame(rows))


def _save_outputs(
    *,
    df: pd.DataFrame,
    file_stem: str,
    series_id: str,
    category: str,
    subcategory: str,
    raw_output_override: Optional[Path] = None,
) -> Dict[str, Optional[str]]:
    raw_dir = DATA_DIR / "raw" / "worldbank"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_path = raw_output_override or (raw_dir / f"{_safe_name(file_stem)}.csv")
    raw_saved = _write_csv(df, raw_path)

    organized_saved: Optional[Path] = None
    category = _normalize_text(category).lower()
    if category:
        organized_dir = DATA_DIR / category
        organized_dir.mkdir(parents=True, exist_ok=True)
        organized_df = df.copy()
        organized_df["category"] = category
        organized_df["subcategory"] = _normalize_text(subcategory).lower()
        organized_saved = _write_csv(
            organized_df[
                [
                    "provider",
                    "dataset",
                    "series_id",
                    "obs_time",
                    "value",
                    "freq",
                    "category",
                    "subcategory",
                    "unit",
                    "country",
                    "region",
                    "extra_json",
                ]
            ],
            organized_dir / f"worldbank_{_safe_name(series_id)}.csv",
        )

    return {
        "raw_path": str(raw_saved),
        "organized_path": str(organized_saved) if organized_saved is not None else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Download one World Bank indicator into this folder.")
    parser.add_argument("--series-id", required=True, help="Indicator id, for example NY.GDP.MKTP.CD")
    parser.add_argument("--country", default="all", help="Country code, for example USA or all")
    parser.add_argument("--category", default="", help="Optional top-level category")
    parser.add_argument("--subcategory", default="", help="Optional subcategory")
    parser.add_argument("--mrv", type=int, default=None, help="Most recent values count")
    parser.add_argument("--output", default="", help="Optional raw output file path override")
    args = parser.parse_args()

    df = _fetch_worldbank_observations(args.series_id, args.country, args.mrv)
    file_stem = f"{args.country}_{args.series_id}"
    result = _save_outputs(
        df=df,
        file_stem=file_stem,
        series_id=args.series_id,
        category=args.category,
        subcategory=args.subcategory,
        raw_output_override=Path(args.output) if args.output else None,
    )
    print(
        f"[saved] provider=worldbank series_id={args.series_id} rows={len(df)} "
        f"raw={result['raw_path']} organized={result['organized_path']}"
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted by user.")
        sys.exit(130)
