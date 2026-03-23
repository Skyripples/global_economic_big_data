from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import pandas as pd
import requests


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
IMF_BASE = "https://sdmxcentral.imf.org/ws/public/sdmxapi/rest"
IMF_LEGACY_JSON_BASE = "https://dataservices.imf.org/REST/SDMX_JSON.svc"
HTTP_TIMEOUT = 40
HTTP_RETRIES = 5
HTTP_BACKOFF = 1.5


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        try:
            return json.dumps(value, ensure_ascii=False)
        except Exception:
            return str(value)
    return str(value).strip()


def _normalize_freq(value: Any) -> str:
    text = _normalize_text(value).upper()
    mapping = {"A": "A", "ANNUAL": "A", "Q": "Q", "QUARTERLY": "Q", "M": "M", "MONTHLY": "M", "W": "W", "WEEKLY": "W", "D": "D", "DAILY": "D"}
    return mapping.get(text, text)


def _normalize_obs_time(value: Any) -> str:
    text = _normalize_text(value).replace("/", "-")
    if not text:
        return ""
    if len(text) == 4:
        return f"{text}-01-01"
    if len(text) == 7:
        return f"{text}-01"
    if "Q" in text.upper() and len(text) >= 6:
        match = text.upper().replace("-", "")
        year = match[:4]
        quarter = match[-1]
        month = {"1": "01", "2": "04", "3": "07", "4": "10"}.get(quarter, "01")
        return f"{year}-{month}-01"
    return text


def _to_float(value: Any) -> Optional[float]:
    try:
        text = str(value).strip()
        if text in {"", ".", "nan", "None"}:
            return None
        return float(text)
    except Exception:
        return None


def _safe_json_dumps(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False)
    except Exception:
        return str(value)


def _first_non_empty(*values: Any) -> str:
    for value in values:
        text = _normalize_text(value)
        if text:
            return text
    return ""


def _write_csv(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path


def _safe_name(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in str(value).strip())
    return cleaned.strip("._") or "data_file"


def _http_get(url: str, *, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None) -> str:
    last_error: Optional[Exception] = None
    for attempt in range(1, HTTP_RETRIES + 1):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=HTTP_TIMEOUT)
            if response.status_code >= 400:
                raise RuntimeError(f"HTTP {response.status_code}: {response.text[:800]}")
            return response.text
        except Exception as exc:
            last_error = exc
            if attempt == HTTP_RETRIES:
                break
            time.sleep(HTTP_BACKOFF * attempt)
    raise RuntimeError(f"GET failed: {url} err={last_error}")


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
        elif col == "freq":
            out[col] = out[col].apply(_normalize_freq)
        else:
            out[col] = out[col].apply(_normalize_text)
    return out.drop_duplicates(subset=["provider", "dataset", "series_id", "obs_time", "value"]).reset_index(drop=True)


def _sdmx_value_code(raw: Any) -> str:
    if isinstance(raw, dict):
        return _first_non_empty(raw.get("id"), raw.get("name"), raw.get("start"))
    return _normalize_text(raw)


def _sdmx_value_name(raw: Any) -> str:
    if isinstance(raw, dict):
        return _first_non_empty(raw.get("name"), raw.get("id"), raw.get("start"))
    return _normalize_text(raw)


def _resolve_sdmx_dimension_value(dim: Dict[str, Any], index_text: str) -> Dict[str, Any]:
    dim_id = _normalize_text(dim.get("id"))
    if index_text == "":
        return {"id": dim_id, "code": "", "name": "", "raw": None}
    try:
        idx = int(index_text)
    except Exception:
        return {"id": dim_id, "code": _normalize_text(index_text), "name": _normalize_text(index_text), "raw": None}
    values = dim.get("values", []) or []
    if idx < 0 or idx >= len(values):
        return {"id": dim_id, "code": _normalize_text(index_text), "name": _normalize_text(index_text), "raw": None}
    raw = values[idx]
    return {"id": dim_id, "code": _sdmx_value_code(raw), "name": _sdmx_value_name(raw), "raw": raw}


def _decode_sdmx_dimension_key(key: Any, dims: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    parts = str(key).split(":") if key not in (None, "") else []
    return [_resolve_sdmx_dimension_value(dim, parts[idx] if idx < len(parts) else "") for idx, dim in enumerate(dims)]


def _decode_sdmx_attribute_refs(values: Any, attr_defs: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    refs = list(values) if isinstance(values, list) else []
    out: Dict[str, Dict[str, Any]] = {}
    for idx, attr_def in enumerate(attr_defs):
        attr_id = _normalize_text(attr_def.get("id"))
        if idx >= len(refs) or refs[idx] in (None, ""):
            out[attr_id] = {"id": attr_id, "code": "", "name": "", "raw": None}
            continue
        out[attr_id] = _resolve_sdmx_dimension_value(attr_def, str(refs[idx]))
    return out


def _extract_observation_value(payload: Any) -> tuple[Optional[float], List[Any]]:
    if isinstance(payload, list):
        if not payload:
            return None, []
        return _to_float(payload[0]), payload[1:]
    return _to_float(payload), []


def _entries_to_code_map(entries: Iterable[Dict[str, Any]]) -> Dict[str, str]:
    return {_normalize_text(entry.get("id")): _normalize_text(entry.get("code")) for entry in entries}


def _entries_to_name_map(entries: Iterable[Dict[str, Any]]) -> Dict[str, str]:
    return {_normalize_text(entry.get("id")): _normalize_text(entry.get("name")) for entry in entries}


def _attr_map_to_code_map(attr_map: Dict[str, Dict[str, Any]]) -> Dict[str, str]:
    return {key: _normalize_text(value.get("code")) for key, value in attr_map.items()}


def _build_series_id(dim_entries: List[Dict[str, Any]], attr_codes: Dict[str, str]) -> str:
    parts: List[str] = []
    for entry in dim_entries:
        dim_id = _normalize_text(entry.get("id"))
        code = _normalize_text(entry.get("code"))
        if not code or dim_id in {"TIME_PERIOD", "TIME", "OBS_TIME"}:
            continue
        parts.append(f"{dim_id}={code}")
    if parts:
        return "|".join(parts)
    return _first_non_empty(attr_codes.get("SERIES_ID"), attr_codes.get("SERIES"))


def _extract_common_fields(
    dim_codes: Dict[str, str],
    dim_names: Dict[str, str],
    attr_codes: Dict[str, str],
    attr_names: Dict[str, str],
) -> Dict[str, str]:
    return {
        "obs_time": _first_non_empty(dim_codes.get("TIME_PERIOD"), dim_codes.get("TIME"), dim_names.get("TIME_PERIOD")),
        "release_time": _first_non_empty(attr_codes.get("RELEASE_TIME"), attr_codes.get("TIME_RELEASE")),
        "vintage_time": _first_non_empty(attr_codes.get("VINTAGE_TIME"), attr_codes.get("VINTAGE")),
        "freq": _normalize_freq(_first_non_empty(dim_codes.get("FREQ"), attr_codes.get("FREQ"), dim_codes.get("FREQUENCY"), attr_codes.get("FREQUENCY"))),
        "country": _first_non_empty(dim_codes.get("REF_AREA"), dim_codes.get("COUNTRY"), dim_codes.get("LOCATION")),
        "region": _first_non_empty(dim_codes.get("REGION"), attr_codes.get("REGION")),
        "unit": _first_non_empty(
            dim_codes.get("UNIT_MEASURE"),
            dim_names.get("UNIT_MEASURE"),
            dim_codes.get("UNIT"),
            dim_names.get("UNIT"),
            attr_codes.get("UNIT_MEASURE"),
            attr_names.get("UNIT_MEASURE"),
        ),
    }


def _parse_sdmx_json_observations(dataset_id: str, payload: Any) -> pd.DataFrame:
    data_root = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data_root, dict):
        raise RuntimeError("IMF observation payload is not SDMX JSON data")

    datasets = data_root.get("dataSets", []) or []
    structures = data_root.get("structures", []) or []
    if not datasets or not structures:
        raise RuntimeError("IMF observation payload is missing dataSets/structures")

    structure = structures[0] if isinstance(structures, list) else structures
    dimensions = structure.get("dimensions", {}) or {}
    attributes = structure.get("attributes", {}) or {}
    dataset_dims = dimensions.get("dataSet", []) or []
    series_dims = dimensions.get("series", []) or []
    observation_dims = dimensions.get("observation", []) or []
    dataset_attr_defs = attributes.get("dataSet", []) or []
    series_attr_defs = attributes.get("series", []) or []
    observation_attr_defs = attributes.get("observation", []) or []

    rows: List[Dict[str, Any]] = []
    for dataset in datasets:
        dataset_dim_entries = _decode_sdmx_dimension_key(dataset.get("key"), dataset_dims)
        dataset_attr_map = _decode_sdmx_attribute_refs(dataset.get("attributes"), dataset_attr_defs)
        dataset_dim_codes = _entries_to_code_map(dataset_dim_entries)
        dataset_dim_names = _entries_to_name_map(dataset_dim_entries)
        dataset_attr_codes = _attr_map_to_code_map(dataset_attr_map)
        dataset_attr_names = {key: _normalize_text(value.get("name")) for key, value in dataset_attr_map.items()}

        series_map = dataset.get("series", {})
        if not isinstance(series_map, dict):
            continue

        for series_key, series_data in series_map.items():
            series_entries = _decode_sdmx_dimension_key(series_key, series_dims)
            series_attr_map = _decode_sdmx_attribute_refs((series_data or {}).get("attributes"), series_attr_defs)
            series_dim_codes = _entries_to_code_map(series_entries)
            series_dim_names = _entries_to_name_map(series_entries)
            series_attr_codes = _attr_map_to_code_map(series_attr_map)
            series_attr_names = {key: _normalize_text(value.get("name")) for key, value in series_attr_map.items()}

            for obs_key, obs_payload in ((series_data or {}).get("observations", {}) or {}).items():
                obs_entries = _decode_sdmx_dimension_key(obs_key, observation_dims)
                obs_value, obs_attr_refs = _extract_observation_value(obs_payload)
                obs_attr_map = _decode_sdmx_attribute_refs(obs_attr_refs, observation_attr_defs)
                obs_dim_codes = _entries_to_code_map(obs_entries)
                obs_dim_names = _entries_to_name_map(obs_entries)
                obs_attr_codes = _attr_map_to_code_map(obs_attr_map)
                obs_attr_names = {key: _normalize_text(value.get("name")) for key, value in obs_attr_map.items()}
                common = _extract_common_fields(
                    {**dataset_dim_codes, **series_dim_codes, **obs_dim_codes},
                    {**dataset_dim_names, **series_dim_names, **obs_dim_names},
                    {**dataset_attr_codes, **series_attr_codes, **obs_attr_codes},
                    {**dataset_attr_names, **series_attr_names, **obs_attr_names},
                )
                attr_codes = {**dataset_attr_codes, **series_attr_codes, **obs_attr_codes}
                rows.append(
                    {
                        "provider": "imf",
                        "dataset": dataset_id,
                        "series_id": _build_series_id(dataset_dim_entries + series_entries + obs_entries, attr_codes),
                        "obs_time": common["obs_time"],
                        "release_time": common["release_time"],
                        "vintage_time": common["vintage_time"],
                        "value": obs_value,
                        "unit": common["unit"],
                        "freq": common["freq"],
                        "category": "",
                        "subcategory": "",
                        "country": common["country"],
                        "region": common["region"],
                        "extra_json": _safe_json_dumps(
                            {
                                "dataset_dimensions": dataset_dim_codes,
                                "series_dimensions": series_dim_codes,
                                "observation_dimensions": obs_dim_codes,
                                "attributes": attr_codes,
                                "raw_observation": obs_payload,
                            }
                        ),
                    }
                )

    return _normalize_frame(pd.DataFrame(rows))


def _iter_imf_compact_series(node: Any) -> Iterable[Dict[str, Any]]:
    if isinstance(node, dict):
        if "Series" in node:
            series = node.get("Series")
            if isinstance(series, list):
                for item in series:
                    if isinstance(item, dict):
                        yield item
            elif isinstance(series, dict):
                yield series
        for key, value in node.items():
            if key != "Series":
                yield from _iter_imf_compact_series(value)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_imf_compact_series(item)


def _parse_imf_compact_data_observations(dataset_id: str, payload: Any) -> pd.DataFrame:
    compact = payload.get("CompactData") if isinstance(payload, dict) else None
    if not isinstance(compact, dict):
        raise RuntimeError("IMF CompactData payload missing CompactData root")

    dataset = compact.get("DataSet")
    if not isinstance(dataset, dict):
        raise RuntimeError("IMF CompactData payload missing DataSet")

    rows: List[Dict[str, Any]] = []
    for series in _iter_imf_compact_series(dataset):
        series_meta = {str(key).lstrip("@"): value for key, value in series.items() if str(key).startswith("@")}
        observations = series.get("Obs", [])
        if isinstance(observations, dict):
            observations = [observations]
        if not isinstance(observations, list):
            continue

        dim_entries = [{"id": key, "code": _normalize_text(value)} for key, value in series_meta.items() if _normalize_text(value)]
        series_id = _build_series_id(dim_entries, {})
        freq = _normalize_freq(series_meta.get("FREQ"))
        country = _first_non_empty(series_meta.get("REF_AREA"), series_meta.get("COUNTRY"))
        unit = _first_non_empty(series_meta.get("UNIT_MEASURE"), series_meta.get("UNIT"))

        for obs in observations:
            if not isinstance(obs, dict):
                continue
            obs_meta = {str(key).lstrip("@"): value for key, value in obs.items() if str(key).startswith("@")}
            rows.append(
                {
                    "provider": "imf",
                    "dataset": dataset_id,
                    "series_id": series_id,
                    "obs_time": _first_non_empty(obs_meta.get("TIME_PERIOD"), obs_meta.get("TIME")),
                    "release_time": _first_non_empty(obs_meta.get("RELEASE_TIME"), obs_meta.get("TIME_RELEASE")),
                    "vintage_time": _first_non_empty(obs_meta.get("VINTAGE_TIME"), obs_meta.get("VINTAGE")),
                    "value": _to_float(obs_meta.get("OBS_VALUE")),
                    "unit": unit,
                    "freq": freq,
                    "category": "",
                    "subcategory": "",
                    "country": country,
                    "region": "",
                    "extra_json": _safe_json_dumps({"series": series_meta, "observation": obs_meta}),
                }
            )

    return _normalize_frame(pd.DataFrame(rows))


def _fetch_imf_observations(dataset_id: str, key: str, start_period: Optional[str], end_period: Optional[str]) -> pd.DataFrame:
    params: Dict[str, Any] = {}
    if start_period:
        params["startPeriod"] = start_period
    if end_period:
        params["endPeriod"] = end_period

    errors: List[str] = []

    sdmx_url = f"{IMF_BASE}/data/{dataset_id}"
    if _normalize_text(key):
        sdmx_url = f"{sdmx_url}/{key}"

    try:
        text = _http_get(
            sdmx_url,
            params=params,
            headers={"Accept": "application/vnd.sdmx.data+json;version=1.0.0-wd"},
        )
        stripped = text.lstrip()
        if stripped.startswith("{"):
            return _parse_sdmx_json_observations(dataset_id, json.loads(text))
        errors.append(f"sdmx_central={stripped[:160]!r}")
    except Exception as exc:
        errors.append(f"sdmx_central={exc}")

    legacy_url = f"{IMF_LEGACY_JSON_BASE}/CompactData/{dataset_id}"
    if _normalize_text(key):
        legacy_url = f"{legacy_url}/{key}"

    try:
        text = _http_get(legacy_url, params=params, headers={"Accept": "application/json"})
        stripped = text.lstrip()
        if stripped.startswith("{"):
            return _parse_imf_compact_data_observations(dataset_id, json.loads(text))
        errors.append(f"legacy_json={stripped[:160]!r}")
    except Exception as exc:
        errors.append(f"legacy_json={exc}")

    raise RuntimeError(
        "IMF data fetch failed. "
        "The public SDMX Central endpoint may not support data queries for this dataset yet. "
        f"attempts={'; '.join(errors)}"
    )


def _single_series_id(df: pd.DataFrame, fallback: str) -> str:
    if "series_id" not in df.columns:
        return fallback
    values = sorted({str(value).strip() for value in df["series_id"].fillna("").tolist() if str(value).strip()})
    return values[0] if len(values) == 1 else fallback


def _save_outputs(
    *,
    df: pd.DataFrame,
    dataset_id: str,
    key: str,
    category: str,
    subcategory: str,
    raw_output_override: Optional[Path] = None,
) -> Dict[str, Optional[str]]:
    raw_dir = DATA_DIR / "raw" / "imf"
    raw_dir.mkdir(parents=True, exist_ok=True)
    file_stem = f"{dataset_id}_{key}" if key else dataset_id
    raw_path = raw_output_override or (raw_dir / f"{_safe_name(file_stem)}.csv")
    raw_saved = _write_csv(df, raw_path)

    organized_saved: Optional[Path] = None
    category = _normalize_text(category).lower()
    if category:
        organized_dir = DATA_DIR / category
        organized_dir.mkdir(parents=True, exist_ok=True)
        series_id = _single_series_id(df, key or dataset_id)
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
            organized_dir / f"imf_{_safe_name(series_id)}.csv",
        )

    return {"raw_path": str(raw_saved), "organized_path": str(organized_saved) if organized_saved is not None else None}


def main() -> None:
    parser = argparse.ArgumentParser(description="Download one IMF dataset/key into this folder.")
    parser.add_argument("--dataset-id", required=True, help="Dataset id, for example IFS")
    parser.add_argument("--key", default="", help="Optional IMF key, for example A.US.PCPI_IX")
    parser.add_argument("--category", default="", help="Optional top-level category")
    parser.add_argument("--subcategory", default="", help="Optional subcategory")
    parser.add_argument("--start-period", default="", help="Optional start period")
    parser.add_argument("--end-period", default="", help="Optional end period")
    parser.add_argument("--output", default="", help="Optional raw output file path override")
    args = parser.parse_args()

    df = _fetch_imf_observations(
        dataset_id=args.dataset_id,
        key=args.key,
        start_period=args.start_period or None,
        end_period=args.end_period or None,
    )
    result = _save_outputs(
        df=df,
        dataset_id=args.dataset_id,
        key=args.key,
        category=args.category,
        subcategory=args.subcategory,
        raw_output_override=Path(args.output) if args.output else None,
    )
    print(
        f"[saved] provider=imf dataset_id={args.dataset_id} rows={len(df)} "
        f"raw={result['raw_path']} organized={result['organized_path']}"
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted by user.")
        sys.exit(130)
