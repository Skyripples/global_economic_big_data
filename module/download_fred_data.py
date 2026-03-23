from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw" / "fred"
LOG_DIR = DATA_DIR / "logs"
FRED_DEFAULT_START = "2020-01-01"
FRED_DEFAULT_END = "2026-12-31"
FRED_BASE = "https://api.stlouisfed.org/fred"

CATEGORY_ZH = {
    "rate": "利率",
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


def _resolve_path(path_str: str) -> Path:
    path = Path(path_str)
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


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


def _normalize_frame(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "provider",
        "dataset",
        "series_id",
        "series_name",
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

    return out.drop_duplicates(subset=["provider", "dataset", "series_id", "obs_time", "value"]).reset_index(drop=True)


def _write_csv(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _ensure_layout(data_dir: Path) -> Dict[str, Path]:
    raw_dir = data_dir / "raw" / "fred"
    logs_dir = data_dir / "logs"
    raw_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    return {"raw": raw_dir, "logs": logs_dir}


def _fetch_series_observations(series_id: str) -> pd.DataFrame:
    meta_params = {
        "api_key": _require_fred_key(),
        "file_type": "json",
        "series_id": series_id,
    }
    meta_response = requests.get(f"{FRED_BASE}/series", params=meta_params, timeout=40)
    meta_response.raise_for_status()
    meta_payload = meta_response.json()
    series_rows = meta_payload.get("seriess", []) or []
    series_meta = series_rows[0] if series_rows else {}

    params = {
        "api_key": _require_fred_key(),
        "file_type": "json",
        "series_id": series_id,
        "observation_start": FRED_DEFAULT_START,
        "observation_end": FRED_DEFAULT_END,
    }
    response = requests.get(f"{FRED_BASE}/series/observations", params=params, timeout=40)
    response.raise_for_status()
    payload = response.json()

    rows: List[Dict[str, Any]] = []
    for item in payload.get("observations", []) or []:
        rows.append(
            {
                "provider": "fred",
                "dataset": "fred",
                "series_id": series_id,
                "series_name": _normalize_text(series_meta.get("title")) or series_id,
                "obs_time": item.get("date"),
                "release_time": "",
                "vintage_time": "",
                "value": item.get("value"),
                "unit": _normalize_text(series_meta.get("units_short") or series_meta.get("units")),
                "freq": _normalize_text(series_meta.get("frequency_short") or series_meta.get("frequency")),
                "category": "",
                "subcategory": "",
                "country": "United States",
                "region": "North America",
                "extra_json": {
                    "series_meta": series_meta,
                    "observation": item,
                },
            }
        )
    return _normalize_frame(pd.DataFrame(rows))


def _organized_frame(df: pd.DataFrame, *, category: str, subcategory: str, series_id: str) -> pd.DataFrame:
    out = _normalize_frame(df).copy()
    out["category"] = _normalize_text(category).lower()
    out["subcategory"] = _normalize_text(subcategory).lower()
    out["series_id"] = series_id
    category_key = _normalize_text(category).lower()
    category_zh = CATEGORY_ZH.get(category_key, category_key or "未分類")
    rows: List[Dict[str, Any]] = []
    for item in out.to_dict("records"):
        english_name = _normalize_text(item.get("series_name") or item.get("series_id"))
        rows.append(
            {
                "中文指標": f"{category_zh}｜{english_name}｜{METRIC_ZH['value']}",
                "英文指標": english_name,
                "資料類別": category_key,
                "子分類": _normalize_text(item.get("subcategory")),
                "資料來源": _normalize_text(item.get("provider")),
                "資料集": _normalize_text(item.get("dataset")),
                "代碼": _normalize_text(item.get("series_id")),
                "日期": _normalize_obs_time(item.get("obs_time")),
                "欄位": "value",
                "數值": _to_float(item.get("value")),
                "頻率": _normalize_text(item.get("freq")),
                "單位": _normalize_text(item.get("unit")),
                "國家": _normalize_text(item.get("country")),
                "地區": _normalize_text(item.get("region")),
                "來源網址": f"https://fred.stlouisfed.org/series/{_normalize_text(item.get('series_id'))}",
                "額外資訊": _normalize_text(item.get("extra_json")),
            }
        )
    return pd.DataFrame(rows, columns=STANDARD_COLUMNS)


def _load_fred_tasks(path: Path) -> List[Dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    tasks = payload.get("tasks", []) if isinstance(payload, dict) else payload
    if not isinstance(tasks, list) or not tasks:
        raise RuntimeError("fred tasks file must contain a non-empty JSON list or dict with tasks")

    normalized: List[Dict[str, Any]] = []
    for index, item in enumerate(tasks):
        if not isinstance(item, dict):
            raise RuntimeError(f"fred task #{index + 1} must be a JSON object")
        provider = _normalize_text(item.get("provider") or "fred").lower()
        if provider != "fred":
            raise RuntimeError(f"download_fred_data.py only supports provider=fred, got {provider!r}")
        normalized.append(
            {
                "provider": "fred",
                "series_id": _normalize_text(item.get("series_id")),
                "category": _normalize_text(item.get("category")).lower(),
                "subcategory": _normalize_text(item.get("subcategory")).lower(),
            }
        )
    return normalized


def _save_single_series(
    *,
    df: pd.DataFrame,
    data_dir: Path,
    series_id: str,
    category: str,
    subcategory: str,
    raw_output_override: Optional[Path] = None,
) -> Dict[str, Optional[str]]:
    layout = _ensure_layout(data_dir)
    raw_path = raw_output_override or (layout["raw"] / f"{_safe_name(series_id)}.csv")
    raw_frame = _normalize_frame(df)[["provider", "dataset", "series_id", "obs_time", "value", "extra_json"]].copy()
    raw_saved = _write_csv(raw_frame, raw_path)

    organized_saved: Optional[Path] = None
    if category:
        organized_dir = data_dir / category
        organized_dir.mkdir(parents=True, exist_ok=True)
        organized_frame = _organized_frame(df, category=category, subcategory=subcategory, series_id=series_id)
        organized_saved = _write_csv(organized_frame, organized_dir / f"fred_{_safe_name(series_id)}.csv")

    return {
        "raw_path": str(raw_saved),
        "organized_path": str(organized_saved) if organized_saved is not None else None,
        "category": category or None,
        "subcategory": subcategory or None,
    }


def fetch_fred_observations_batch(tasks: List[Dict[str, Any]], out_dir: Path, logger=print) -> Dict[str, Any]:
    layout = _ensure_layout(out_dir)
    results: List[Dict[str, Any]] = []
    errors: Dict[str, str] = {}

    if logger is not None:
        logger(f"[start] mode=observations provider=fred tasks={len(tasks)}")

    for index, task in enumerate(tasks):
        series_id = _normalize_text(task.get("series_id"))
        category = _normalize_text(task.get("category")).lower()
        subcategory = _normalize_text(task.get("subcategory")).lower()
        if not series_id:
            errors[f"task_{index + 1}"] = "missing series_id"
            if logger is not None:
                logger(f"[error] task={index + 1}: missing series_id")
            continue

        try:
            df = _fetch_series_observations(series_id)
            saved = _save_single_series(
                df=df,
                data_dir=out_dir,
                series_id=series_id,
                category=category,
                subcategory=subcategory,
            )
            results.append(
                {
                    "series_id": series_id,
                    "category": category,
                    "subcategory": subcategory,
                    "raw_path": saved["raw_path"],
                    "organized_path": saved["organized_path"],
                    "rows": int(len(df)),
                }
            )
            if logger is not None:
                logger(
                    f"[done] series={series_id} rows={len(df)} raw={saved['raw_path']} organized={saved['organized_path']}"
                )
            time.sleep(0.2)
        except Exception as exc:
            errors[series_id] = f"{type(exc).__name__}: {exc}"
            if logger is not None:
                logger(f"[error] series={series_id}: {errors[series_id]}")

    manifest_df = pd.DataFrame(results, columns=["series_id", "category", "subcategory", "raw_path", "organized_path", "rows"])
    manifest_path = _write_csv(manifest_df, layout["logs"] / "fred_observations_manifest.csv")

    error_rows = [
        {"provider": "fred", "label": label, "error": message}
        for label, message in sorted(errors.items())
    ]
    error_log_path = _write_csv(pd.DataFrame(error_rows, columns=["provider", "label", "error"]), layout["logs"] / "fred_download_failures.csv")

    summary = {
        "mode": "observations",
        "provider": "fred",
        "tasks_total": len(tasks),
        "tasks_success": len(results),
        "tasks_failed": errors,
        "manifest_path": str(manifest_path),
        "raw_outputs": [item["raw_path"] for item in results],
        "organized_outputs": [item["organized_path"] for item in results if item["organized_path"]],
        "window_start": FRED_DEFAULT_START,
        "window_end": FRED_DEFAULT_END,
        "failure_log_path": str(error_log_path),
    }
    summary_path = layout["logs"] / "fred_observations_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    if logger is not None:
        logger("[summary]")
        logger(json.dumps(summary, ensure_ascii=False, indent=2))
    return {"summary": summary, "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Download FRED series into this folder.")
    parser.add_argument("--series-id", default="", help="Optional single FRED series id, for example FEDFUNDS")
    parser.add_argument("--category", default="", help="Optional top-level category, for example rate or macro")
    parser.add_argument("--subcategory", default="", help="Optional subcategory, mainly used for macro series")
    parser.add_argument("--start-date", default="", help="Ignored. FRED start date is fixed to 2020-01-01")
    parser.add_argument("--end-date", default="", help="Ignored. FRED end date is fixed to 2026-12-31")
    parser.add_argument("--tasks-file", default="fred_tasks.json", help="FRED tasks JSON path for batch download mode")
    parser.add_argument("--out-dir", default="data", help="Output directory root, default is data/")
    parser.add_argument("--output", default="", help="Optional raw output file path override")
    args = parser.parse_args()

    out_dir = _resolve_path(args.out_dir)

    if not args.series_id:
        tasks_path = _resolve_path(args.tasks_file)
        tasks = _load_fred_tasks(tasks_path)
        print(f"[tasks] loaded={tasks_path}")
        batch = fetch_fred_observations_batch(tasks=tasks, out_dir=out_dir, logger=print)
        print(
            f"[done] provider=fred tasks={len(tasks)} success={batch['summary']['tasks_success']} "
            f"failure_log={batch['summary']['failure_log_path']}"
        )
        return

    df = _fetch_series_observations(args.series_id)
    result = _save_single_series(
        df=df,
        data_dir=out_dir,
        series_id=args.series_id,
        category=_normalize_text(args.category).lower(),
        subcategory=_normalize_text(args.subcategory).lower(),
        raw_output_override=_resolve_path(args.output) if args.output else None,
    )
    print(
        f"[saved] provider=fred series_id={args.series_id} rows={len(df)} "
        f"raw={result['raw_path']} organized={result['organized_path']}"
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted by user.")
        sys.exit(130)
