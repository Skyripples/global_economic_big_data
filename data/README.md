# data/

這個資料夾主要放下載後與標準化後的輸出資料。

目前設計原則：
- `data/raw/` 放 raw data
- 其餘分類資料夾放標準化後的 CSV
- `data/catalog/` 放 catalog
- `data/logs/` 放下載與批次執行 log

這些檔案多數都是可重建的生成物，GitHub 預設不追蹤整個 `data/` 內容。
如果你需要重新產出，直接重新執行 `main.py` 或對應下載模組即可。
