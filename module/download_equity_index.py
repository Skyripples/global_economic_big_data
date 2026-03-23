from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List
import time
import traceback

import pandas as pd
import yfinance as yf


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_ROOT = BASE_DIR / "data"
RAW_DIR = DATA_ROOT / "raw" / "yfinance"
OUTPUT_DIR = DATA_ROOT / "equity_index"
CATALOG_DIR = DATA_ROOT / "catalog"
LOG_DIR = DATA_ROOT / "logs"

START_DATE = "2020-01-01"
END_DATE = "2026-12-31"
SLEEP_SECONDS = 0.5


for path in [RAW_DIR, OUTPUT_DIR, CATALOG_DIR, LOG_DIR]:
    path.mkdir(parents=True, exist_ok=True)


CATEGORY_ZH = "股市指數"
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


INDEX_CATALOG: List[Dict[str, str]] = [
    {"symbol": "^GSPC", "name": "S&P 500", "region": "North America", "country": "United States", "category": "broad_market", "provider": "Yahoo Finance"},
    {"symbol": "^IXIC", "name": "NASDAQ Composite", "region": "North America", "country": "United States", "category": "broad_market", "provider": "Yahoo Finance"},
    {"symbol": "^DJI", "name": "Dow Jones Industrial Average", "region": "North America", "country": "United States", "category": "broad_market", "provider": "Yahoo Finance"},
    {"symbol": "^RUT", "name": "Russell 2000", "region": "North America", "country": "United States", "category": "style_factor", "provider": "Yahoo Finance"},
    {"symbol": "^VIX", "name": "CBOE Volatility Index", "region": "North America", "country": "United States", "category": "volatility", "provider": "Yahoo Finance"},
    {"symbol": "^NYA", "name": "NYSE Composite", "region": "North America", "country": "United States", "category": "broad_market", "provider": "Yahoo Finance"},
    {"symbol": "^MID", "name": "S&P 400 MidCap", "region": "North America", "country": "United States", "category": "style_factor", "provider": "Yahoo Finance"},
    {"symbol": "^SP600", "name": "S&P 600 SmallCap", "region": "North America", "country": "United States", "category": "style_factor", "provider": "Yahoo Finance"},
    {"symbol": "^GSPTSE", "name": "S&P/TSX Composite", "region": "North America", "country": "Canada", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^TX60", "name": "S&P/TSX 60", "region": "North America", "country": "Canada", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^STOXX50E", "name": "EURO STOXX 50", "region": "Europe", "country": "Eurozone", "category": "broad_market", "provider": "Yahoo Finance"},
    {"symbol": "^FTSE", "name": "FTSE 100", "region": "Europe", "country": "United Kingdom", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^GDAXI", "name": "DAX", "region": "Europe", "country": "Germany", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^FCHI", "name": "CAC 40", "region": "Europe", "country": "France", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^IBEX", "name": "IBEX 35", "region": "Europe", "country": "Spain", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "FTSEMIB.MI", "name": "FTSE MIB", "region": "Europe", "country": "Italy", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^AEX", "name": "AEX", "region": "Europe", "country": "Netherlands", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^SSMI", "name": "SMI", "region": "Europe", "country": "Switzerland", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^OMX", "name": "OMX Stockholm 30", "region": "Europe", "country": "Sweden", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^OSEAX", "name": "Oslo All Share", "region": "Europe", "country": "Norway", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^ATX", "name": "ATX", "region": "Europe", "country": "Austria", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^BFX", "name": "BEL 20", "region": "Europe", "country": "Belgium", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^PSI20", "name": "PSI 20", "region": "Europe", "country": "Portugal", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^OMXC25", "name": "OMX Copenhagen 25", "region": "Europe", "country": "Denmark", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^OMXH25", "name": "OMX Helsinki 25", "region": "Europe", "country": "Finland", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^WIG20", "name": "WIG20", "region": "Europe", "country": "Poland", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "IMOEX.ME", "name": "MOEX Russia Index", "region": "Europe", "country": "Russia", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^N225", "name": "Nikkei 225", "region": "Asia", "country": "Japan", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^TOPX", "name": "TOPIX", "region": "Asia", "country": "Japan", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^HSI", "name": "Hang Seng Index", "region": "Asia", "country": "Hong Kong", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^HSCE", "name": "Hang Seng China Enterprises Index", "region": "Asia", "country": "Hong Kong", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "000001.SS", "name": "Shanghai Composite", "region": "Asia", "country": "China", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "399001.SZ", "name": "Shenzhen Component", "region": "Asia", "country": "China", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "000300.SS", "name": "CSI 300", "region": "Asia", "country": "China", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^TWII", "name": "TAIEX", "region": "Asia", "country": "Taiwan", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^KS11", "name": "KOSPI", "region": "Asia", "country": "South Korea", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^KQ11", "name": "KOSDAQ", "region": "Asia", "country": "South Korea", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^STI", "name": "Straits Times Index", "region": "Asia", "country": "Singapore", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^BSESN", "name": "BSE SENSEX", "region": "Asia", "country": "India", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^NSEI", "name": "NIFTY 50", "region": "Asia", "country": "India", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^JKSE", "name": "Jakarta Composite Index", "region": "Asia", "country": "Indonesia", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^KLSE", "name": "FTSE Bursa Malaysia KLCI", "region": "Asia", "country": "Malaysia", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^SET.BK", "name": "SET Index", "region": "Asia", "country": "Thailand", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^PSEI.PS", "name": "PSEi Composite", "region": "Asia", "country": "Philippines", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^VNINDEX.VN", "name": "VN Index", "region": "Asia", "country": "Vietnam", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^AXJO", "name": "S&P/ASX 200", "region": "Oceania", "country": "Australia", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^AORD", "name": "All Ordinaries", "region": "Oceania", "country": "Australia", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^NZ50", "name": "S&P/NZX 50", "region": "Oceania", "country": "New Zealand", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^BVSP", "name": "Bovespa", "region": "Latin America", "country": "Brazil", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^MXX", "name": "S&P/BMV IPC", "region": "Latin America", "country": "Mexico", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^IPSA", "name": "S&P IPSA", "region": "Latin America", "country": "Chile", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^MERV", "name": "MERVAL", "region": "Latin America", "country": "Argentina", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^IGPA", "name": "IGPA", "region": "Latin America", "country": "Chile", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^COLCAP", "name": "COLCAP", "region": "Latin America", "country": "Colombia", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^SPBLPGPT", "name": "S&P/BVL Peru General", "region": "Latin America", "country": "Peru", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^TA125.TA", "name": "TA-125", "region": "Middle East", "country": "Israel", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^CASE30", "name": "EGX 30", "region": "Africa", "country": "Egypt", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^JN0U.JO", "name": "FTSE/JSE Top 40", "region": "Africa", "country": "South Africa", "category": "country", "provider": "Yahoo Finance"},
    {"symbol": "^NSEBANK", "name": "NSE Banking Index", "region": "Africa", "country": "Kenya", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLB", "name": "Materials Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLE", "name": "Energy Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLF", "name": "Financial Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLI", "name": "Industrial Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLK", "name": "Technology Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLP", "name": "Consumer Staples Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLU", "name": "Utilities Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLV", "name": "Health Care Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLY", "name": "Consumer Discretionary Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLRE", "name": "Real Estate Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "XLC", "name": "Communication Services Select Sector SPDR", "region": "North America", "country": "United States", "category": "sector", "provider": "Yahoo Finance"},
    {"symbol": "IWD", "name": "iShares Russell 1000 Value ETF", "region": "North America", "country": "United States", "category": "style_factor", "provider": "Yahoo Finance"},
    {"symbol": "IWF", "name": "iShares Russell 1000 Growth ETF", "region": "North America", "country": "United States", "category": "style_factor", "provider": "Yahoo Finance"},
    {"symbol": "QUAL", "name": "iShares MSCI USA Quality Factor ETF", "region": "North America", "country": "United States", "category": "style_factor", "provider": "Yahoo Finance"},
    {"symbol": "MTUM", "name": "iShares MSCI USA Momentum Factor ETF", "region": "North America", "country": "United States", "category": "style_factor", "provider": "Yahoo Finance"},
    {"symbol": "USMV", "name": "iShares MSCI USA Min Vol Factor ETF", "region": "North America", "country": "United States", "category": "style_factor", "provider": "Yahoo Finance"},
    {"symbol": "SIZE", "name": "iShares MSCI USA Size Factor ETF", "region": "North America", "country": "United States", "category": "style_factor", "provider": "Yahoo Finance"},
    {"symbol": "DVY", "name": "iShares Select Dividend ETF", "region": "North America", "country": "United States", "category": "dividend", "provider": "Yahoo Finance"},
    {"symbol": "VIG", "name": "Vanguard Dividend Appreciation ETF", "region": "North America", "country": "United States", "category": "dividend", "provider": "Yahoo Finance"},
    {"symbol": "SDY", "name": "SPDR S&P Dividend ETF", "region": "North America", "country": "United States", "category": "dividend", "provider": "Yahoo Finance"},
    {"symbol": "ESGU", "name": "iShares ESG Aware MSCI USA ETF", "region": "North America", "country": "United States", "category": "esg", "provider": "Yahoo Finance"},
    {"symbol": "SUSA", "name": "iShares MSCI USA ESG Select ETF", "region": "North America", "country": "United States", "category": "esg", "provider": "Yahoo Finance"},
    {"symbol": "VNQ", "name": "Vanguard Real Estate ETF", "region": "North America", "country": "United States", "category": "property", "provider": "Yahoo Finance"},
    {"symbol": "SCHH", "name": "Schwab U.S. REIT ETF", "region": "North America", "country": "United States", "category": "property", "provider": "Yahoo Finance"},
    {"symbol": "BOTZ", "name": "Global X Robotics & Artificial Intelligence ETF", "region": "Global", "country": "Global", "category": "theme", "provider": "Yahoo Finance"},
    {"symbol": "SOXX", "name": "iShares Semiconductor ETF", "region": "Global", "country": "Global", "category": "theme", "provider": "Yahoo Finance"},
    {"symbol": "ICLN", "name": "iShares Global Clean Energy ETF", "region": "Global", "country": "Global", "category": "theme", "provider": "Yahoo Finance"},
]


def save_catalog() -> pd.DataFrame:
    df = pd.DataFrame(INDEX_CATALOG)
    df = df.sort_values(["category", "region", "country", "symbol"]).reset_index(drop=True)
    out_path = CATALOG_DIR / "equity_index_catalog.csv"
    df.to_csv(out_path, index=False)
    print(f"[OK] catalog saved: {out_path}")
    return df


def get_history(symbol: str, start: str, end: str) -> pd.DataFrame:
    ticker = yf.Ticker(symbol)
    df = ticker.history(start=start, end=end, auto_adjust=False)
    if df is None or df.empty:
        return pd.DataFrame()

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
    return df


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
                    "資料類別": "equity_index",
                    "子分類": meta["category"],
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
    )


def build_raw_output_frame(raw_df: pd.DataFrame) -> pd.DataFrame:
    cols = ["obs_time", "open", "high", "low", "close", "adj_close", "volume", "dividends", "stock_splits"]
    return raw_df[cols].copy().sort_values("obs_time").reset_index(drop=True)


def main() -> None:
    catalog_df = save_catalog()
    download_log = []

    for meta in INDEX_CATALOG:
        symbol = meta["symbol"]
        name = meta["name"]
        print(f"[DOWNLOADING] {symbol} | {name}")

        try:
            raw_df = get_history(symbol=symbol, start=START_DATE, end=END_DATE)
            if raw_df.empty:
                print(f"[WARN] no data: {symbol}")
                download_log.append({"symbol": symbol, "name": name, "status": "no_data", "rows": 0, "error": ""})
                time.sleep(SLEEP_SECONDS)
                continue

            raw_output_df = build_raw_output_frame(raw_df)
            out_df = build_standardized_output_frame(raw_df, meta)
            file_name = f"{safe_filename(symbol)}.csv"
            raw_path = RAW_DIR / f"equity_index_{file_name}"
            out_path = OUTPUT_DIR / file_name

            raw_output_df.to_csv(raw_path, index=False, encoding="utf-8-sig")
            out_df.to_csv(out_path, index=False, encoding="utf-8-sig")

            download_log.append({"symbol": symbol, "name": name, "status": "success", "rows": len(out_df), "error": ""})
            print(f"[OK] saved: {out_path} | rows={len(out_df)}")
            time.sleep(SLEEP_SECONDS)
        except Exception as exc:
            print(f"[ERROR] {symbol}: {exc}")
            download_log.append({"symbol": symbol, "name": name, "status": "error", "rows": 0, "error": str(exc)})
            traceback.print_exc()
            time.sleep(SLEEP_SECONDS)

    log_df = pd.DataFrame(download_log)
    log_path = LOG_DIR / "equity_index_download_log.csv"
    log_df.to_csv(log_path, index=False)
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
