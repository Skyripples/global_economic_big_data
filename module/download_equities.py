from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
from typing import Dict, List
import time
import traceback
from datetime import date

import pandas as pd
import yfinance as yf


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_ROOT = BASE_DIR / "data"
RAW_DIR = DATA_ROOT / "raw" / "yfinance"
OUTPUT_DIR = DATA_ROOT / "equities"
CATALOG_DIR = DATA_ROOT / "catalog"
LOG_DIR = DATA_ROOT / "logs"

START_DATE = "2020-01-01"
END_DATE = date.today().isoformat()
SLEEP_SECONDS = 0.5


for path in [RAW_DIR, OUTPUT_DIR, CATALOG_DIR, LOG_DIR]:
    path.mkdir(parents=True, exist_ok=True)


CATEGORY_ZH = "個股"
METRIC_ZH = {
    "open": "開盤價",
    "high": "最高價",
    "low": "最低價",
    "close": "收盤價",
    "adj_close": "還原收盤價",
    "volume": "成交量",
    "dividends": "股利",
    "stock_splits": "股票分割",
}

METRIC_UNIT = {
    "open": "price",
    "high": "price",
    "low": "price",
    "close": "price",
    "adj_close": "price",
    "volume": "shares",
    "dividends": "cash",
    "stock_splits": "ratio",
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


# Global Top 100 listed companies by market cap
# Source reference used for initial universe construction:
# CompaniesMarketCap top ranking snapshot (dynamic ranking, may change over time)
EQUITY_CATALOG: List[Dict[str, str]] = [
    {"symbol": "NVDA", "name": "NVIDIA", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "AAPL", "name": "Apple", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "GOOG", "name": "Alphabet", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "MSFT", "name": "Microsoft", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "AMZN", "name": "Amazon", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "META", "name": "Meta Platforms", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "BRK-B", "name": "Berkshire Hathaway", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "TSM", "name": "TSMC", "region": "Asia", "country": "Taiwan", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "AVGO", "name": "Broadcom", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "TSLA", "name": "Tesla", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},

    {"symbol": "005930.KS", "name": "Samsung Electronics", "region": "Asia", "country": "South Korea", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "LLY", "name": "Eli Lilly", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "JPM", "name": "JPMorgan Chase", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "XOM", "name": "Exxon Mobil", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "V", "name": "Visa", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "TCEHY", "name": "Tencent", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "JNJ", "name": "Johnson & Johnson", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "ASML", "name": "ASML", "region": "Europe", "country": "Netherlands", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "MU", "name": "Micron Technology", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "MA", "name": "Mastercard", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},

    {"symbol": "000660.KS", "name": "SK Hynix", "region": "Asia", "country": "South Korea", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "COST", "name": "Costco", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "ORCL", "name": "Oracle", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "CVX", "name": "Chevron", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "NFLX", "name": "Netflix", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "1398.HK", "name": "ICBC", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "ABBV", "name": "AbbVie", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "PLTR", "name": "Palantir", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "601939.SS", "name": "China Construction Bank", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "BAC", "name": "Bank of America", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},

    {"symbol": "601288.SS", "name": "Agricultural Bank of China", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "0857.HK", "name": "PetroChina", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "PG", "name": "Procter & Gamble", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "AMD", "name": "AMD", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "ROG.SW", "name": "Roche", "region": "Europe", "country": "Switzerland", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "KO", "name": "Coca-Cola", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "HD", "name": "Home Depot", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "CAT", "name": "Caterpillar", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "CSCO", "name": "Cisco", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "GE", "name": "General Electric", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},

    {"symbol": "BABA", "name": "Alibaba", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "LRCX", "name": "Lam Research", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "AZN", "name": "AstraZeneca", "region": "Europe", "country": "United Kingdom", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "AMAT", "name": "Applied Materials", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "MRK", "name": "Merck", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "NVS", "name": "Novartis", "region": "Europe", "country": "Switzerland", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "300750.SZ", "name": "CATL", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "TM", "name": "Toyota", "region": "Asia", "country": "Japan", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "RTX", "name": "RTX", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "HSBC", "name": "HSBC", "region": "Europe", "country": "United Kingdom", "subcategory": "mega_cap", "provider": "Yahoo Finance"},

    {"symbol": "600519.SS", "name": "Kweichow Moutai", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "MC.PA", "name": "LVMH", "region": "Europe", "country": "France", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "601988.SS", "name": "Bank of China", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "MS", "name": "Morgan Stanley", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "SHEL", "name": "Shell", "region": "Europe", "country": "United Kingdom", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "PM", "name": "Philip Morris International", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "UNH", "name": "UnitedHealth", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "NESN.SW", "name": "Nestlé", "region": "Europe", "country": "Switzerland", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "GS", "name": "Goldman Sachs", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "WFC", "name": "Wells Fargo", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},

    {"symbol": "TMUS", "name": "T-Mobile US", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "IHC.AE", "name": "International Holding Company", "region": "Middle East", "country": "UAE", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "GEV", "name": "GE Vernova", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "IBM", "name": "IBM", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "LIN", "name": "Linde", "region": "Europe", "country": "United Kingdom", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "RY", "name": "Royal Bank of Canada", "region": "North America", "country": "Canada", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "MCD", "name": "McDonald's", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "0941.HK", "name": "China Mobile", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "INTC", "name": "Intel", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "OR.PA", "name": "L'Oréal", "region": "Europe", "country": "France", "subcategory": "mega_cap", "provider": "Yahoo Finance"},

    {"symbol": "VZ", "name": "Verizon", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "SAP", "name": "SAP", "region": "Europe", "country": "Germany", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "PEP", "name": "PepsiCo", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "RELIANCE.NS", "name": "Reliance Industries", "region": "Asia", "country": "India", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "CBA.AX", "name": "Commonwealth Bank", "region": "Oceania", "country": "Australia", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "AXP", "name": "American Express", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "PRX.AS", "name": "Prosus", "region": "Europe", "country": "Netherlands", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "RMS.PA", "name": "Hermès", "region": "Europe", "country": "France", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "T", "name": "AT&T", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "KLAC", "name": "KLA", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},

    {"symbol": "C", "name": "Citigroup", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "0883.HK", "name": "CNOOC", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "TTE", "name": "TotalEnergies", "region": "Europe", "country": "France", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "AMGN", "name": "Amgen", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "NEE", "name": "NextEra Energy", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "MUFG", "name": "Mitsubishi UFJ Financial", "region": "Asia", "country": "Japan", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "SIE.DE", "name": "Siemens", "region": "Europe", "country": "Germany", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "ABT", "name": "Abbott Laboratories", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "CRM", "name": "Salesforce", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "ITX.MC", "name": "Inditex", "region": "Europe", "country": "Spain", "subcategory": "mega_cap", "provider": "Yahoo Finance"},

    {"symbol": "DTE.DE", "name": "Deutsche Telekom", "region": "Europe", "country": "Germany", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "DIS", "name": "Walt Disney", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "TMO", "name": "Thermo Fisher Scientific", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "TJX", "name": "TJX Companies", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "601628.SS", "name": "China Life Insurance", "region": "Asia", "country": "China", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "TXN", "name": "Texas Instruments", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "GILD", "name": "Gilead Sciences", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
    {"symbol": "ISRG", "name": "Intuitive Surgical", "region": "North America", "country": "United States", "subcategory": "mega_cap", "provider": "Yahoo Finance"},
]


def save_catalog() -> pd.DataFrame:
    df = pd.DataFrame(EQUITY_CATALOG)
    df = df.sort_values(["region", "country", "symbol"]).reset_index(drop=True)
    out_path = CATALOG_DIR / "equities_top100_catalog.csv"
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"[OK] catalog saved: {out_path}")
    return df


def get_history(symbol: str, start: str, end: str) -> tuple[pd.DataFrame, str]:
    ticker = yf.Ticker(symbol)
    stdout_buffer = io.StringIO()
    stderr_buffer = io.StringIO()

    with contextlib.redirect_stdout(stdout_buffer), contextlib.redirect_stderr(stderr_buffer):
        df = ticker.history(start=start, end=end, auto_adjust=False)

    yf_message = stderr_buffer.getvalue().strip()

    if df is None or df.empty:
        return pd.DataFrame(), yf_message

    df = df.reset_index()

    if "Date" in df.columns:
        dt_col = "Date"
    elif "Datetime" in df.columns:
        dt_col = "Datetime"
    else:
        raise ValueError(f"{symbol} missing Date/Datetime column")

    df.rename(
        columns={
            dt_col: "obs_time",
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Adj Close": "adj_close",
            "Volume": "volume",
            "Dividends": "dividends",
            "Stock Splits": "stock_splits",
        },
        inplace=True,
    )

    for col in ["open", "high", "low", "close", "adj_close", "volume", "dividends", "stock_splits"]:
        if col not in df.columns:
            df[col] = pd.NA

    df["obs_time"] = pd.to_datetime(df["obs_time"], utc=False).dt.tz_localize(None).dt.strftime("%Y-%m-%d")
    return df, yf_message


def build_standardized_output_frame(raw_df: pd.DataFrame, meta: Dict[str, str]) -> pd.DataFrame:
    rows = []
    source_url = f"https://finance.yahoo.com/quote/{meta['symbol']}/history"
    for item in raw_df.sort_values("obs_time").to_dict("records"):
        extra_json = {
            "symbol": meta["symbol"],
            "name": meta["name"],
            "provider": meta["provider"],
            "source": "yfinance",
        }
        for metric_name in ["open", "high", "low", "close", "adj_close", "volume", "dividends", "stock_splits"]:
            value = item.get(metric_name)
            if pd.isna(value):
                continue
            rows.append(
                {
                    "中文指標": f"{CATEGORY_ZH}｜{meta['name']}｜{METRIC_ZH[metric_name]}",
                    "英文指標": f"{meta['name']} {metric_name}",
                    "資料類別": "equities",
                    "子分類": meta["subcategory"],
                    "資料來源": "yfinance",
                    "資料集": "yfinance_history",
                    "代碼": meta["symbol"],
                    "日期": item["obs_time"],
                    "欄位": metric_name,
                    "數值": value,
                    "頻率": "1d",
                    "單位": METRIC_UNIT.get(metric_name, ""),
                    "國家": meta["country"],
                    "地區": meta["region"],
                    "來源網址": source_url,
                    "額外資訊": json.dumps(extra_json, ensure_ascii=False),
                }
            )
    return pd.DataFrame(rows, columns=STANDARD_COLUMNS)


def safe_filename(symbol: str) -> str:
    return (
        symbol.replace("^", "")
        .replace("/", "_")
        .replace("\\", "_")
        .replace(".", "_")
        .replace("=", "_")
        .replace(":", "_")
        .replace("-", "_")
    )


def build_raw_output_frame(raw_df: pd.DataFrame) -> pd.DataFrame:
    cols = ["obs_time", "open", "high", "low", "close", "adj_close", "volume", "dividends", "stock_splits"]
    return raw_df[cols].copy().sort_values("obs_time").reset_index(drop=True)


def main() -> None:
    catalog_df = save_catalog()
    download_log = []

    for meta in EQUITY_CATALOG:
        symbol = meta["symbol"]
        name = meta["name"]
        print(f"[DOWNLOADING] {symbol} | {name}")

        try:
            raw_df, yf_message = get_history(symbol=symbol, start=START_DATE, end=END_DATE)

            if raw_df.empty:
                print(f"[WARN] no data: {symbol}")
                download_log.append(
                    {
                        "symbol": symbol,
                        "name": name,
                        "status": "no_data",
                        "rows": 0,
                        "error": yf_message,
                    }
                )
                time.sleep(SLEEP_SECONDS)
                continue

            raw_output_df = build_raw_output_frame(raw_df)
            out_df = build_standardized_output_frame(raw_df, meta)
            file_name = f"{safe_filename(symbol)}.csv"
            raw_path = RAW_DIR / f"equities_{file_name}"
            out_path = OUTPUT_DIR / file_name

            raw_output_df.to_csv(raw_path, index=False, encoding="utf-8-sig")
            out_df.to_csv(out_path, index=False, encoding="utf-8-sig")

            download_log.append(
                {
                    "symbol": symbol,
                    "name": name,
                    "status": "success",
                    "rows": len(out_df),
                    "error": yf_message,
                }
            )
            print(f"[OK] saved: {out_path} | rows={len(out_df)}")
            time.sleep(SLEEP_SECONDS)

        except Exception as exc:
            print(f"[ERROR] {symbol}: {exc}")
            download_log.append(
                {"symbol": symbol, "name": name, "status": "error", "rows": 0, "error": str(exc)}
            )
            traceback.print_exc()
            time.sleep(SLEEP_SECONDS)

    log_df = pd.DataFrame(download_log)
    log_path = LOG_DIR / "equities_top100_download_log.csv"
    log_df.to_csv(log_path, index=False, encoding="utf-8-sig")
    print(f"[OK] download log saved: {log_path}")

    success_count = int((log_df["status"] == "success").sum()) if not log_df.empty else 0
    no_data_count = int((log_df["status"] == "no_data").sum()) if not log_df.empty else 0
    error_count = int((log_df["status"] == "error").sum()) if not log_df.empty else 0

    print("\n===== SUMMARY =====")
    print(f"catalog_count={len(catalog_df)}")
    print(f"success_count={success_count}")
    print(f"no_data_count={no_data_count}")
    print(f"error_count={error_count}")


if __name__ == "__main__":
    main()
