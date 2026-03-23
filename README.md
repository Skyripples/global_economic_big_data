# Global Economic Big Data

## 專案目的
這個專案目前定位為一個小型但可執行的「金融 / 宏觀資料下載與標準化平台」。

專案目標很單純：
- 下載 raw data
- 將 raw data 標準化
- 依資料類別落地到 `data/` 底下對應資料夾
- 重跑時直接覆蓋，不做備份

本專案不延伸到：
- 交易策略
- signal 生成
- 自動下單
- 投資組合管理

## 目前架構
```text
global_economic_big_data/
├─ main.py
├─ fred_tasks.json
├─ research_tasks.example.json
├─ README.md
├─ setting/
│  ├─ .env
│  └─ requirements.txt
├─ module/
│  ├─ download_fred_data.py
│  ├─ download_imf_data.py
│  ├─ download_oecd_data.py
│  ├─ download_worldbank_data.py
│  ├─ download_equity_index.py
│  ├─ download_equities.py
│  ├─ download_rate.py
│  ├─ download_bonds.py
│  ├─ download_fx.py
│  ├─ download_commoities.py
│  ├─ download_crypto.py
│  └─ download_marco.py
└─ data/
   ├─ raw/
   ├─ catalog/
   ├─ equity_index/
   ├─ equities/
   ├─ rate/
   ├─ bond/
   ├─ fx/
   ├─ commodities/
   ├─ crypto/
   ├─ macro/
   └─ logs/
```

## 12 個下載模組
### 四大來源模組
- `module/download_fred_data.py`
- `module/download_imf_data.py`
- `module/download_oecd_data.py`
- `module/download_worldbank_data.py`

### 八大金融分類模組
- `module/download_equity_index.py`
- `module/download_equities.py`
- `module/download_rate.py`
- `module/download_bonds.py`
- `module/download_fx.py`
- `module/download_commoities.py`
- `module/download_crypto.py`
- `module/download_marco.py`

## main.py 的功能
新的 [main.py](./main.py) 是總入口，但目前只負責協調「8 大金融分類模組」。

執行流程是：
1. 逐批執行分類下載模組
2. 各模組先把 raw data 寫到 `data/raw/...`
3. 各模組再把標準化結果直接寫到 `data/{category}/`

也就是：
`download -> raw -> standardize -> data/{category}`

`main.py` 不負責四大來源的 catalog/單點下載細節，那些仍由各自的下載模組獨立負責。

## data/ 目錄說明
### raw
`data/raw/` 只放 raw data 或近 raw data。

目前已用到的 raw 子目錄包含：
- `data/raw/fred/`
- `data/raw/yfinance/`
- `data/raw/binance/`
- `data/raw/coinmetrics/`
- `data/raw/defillama/`
- `data/raw/imf/`
- `data/raw/oecd/`
- `data/raw/worldbank/`

### 標準化後分類資料夾
標準化後資料直接放在：
- `data/equity_index/`
- `data/equities/`
- `data/rate/`
- `data/bond/`
- `data/fx/`
- `data/commodities/`
- `data/crypto/`
- `data/macro/`

### catalog
`data/catalog/` 放 catalog 類輸出。

### logs
`data/logs/` 放批次下載結果、失敗紀錄、manifest、summary。

## 標準化資料規則
目前分類資料夾內的最終 CSV 都採同一種概念：
- 第一欄固定為 `中文指標`
- 其餘欄位為標準化後欄位，例如：
  - `英文指標`
  - `資料類別`
  - `子分類`
  - `資料來源`
  - `資料集`
  - `代碼`
  - `日期`
  - `欄位`
  - `數值`
  - `頻率`
  - `單位`
  - `國家`
  - `地區`
  - `來源網址`
  - `額外資訊`

raw 與標準化資料是分開放的：
- raw 只放 `data/raw/...`
- 標準化後資料只放 `data/{category}/...`

## 目前支援範圍
### 四大來源
- `FRED`
- `IMF`
- `OECD`
- `World Bank`

### 八大金融分類
- `equity_index`
- `equities`
- `rate`
- `bond`
- `fx`
- `commodities`
- `crypto`
- `macro`

## 執行方式
### 1. 啟用虛擬環境
```powershell
cd C:\Users\Skyripples\Desktop\global_economic_big_data
.\.venv\Scripts\Activate.ps1
```

### 2. 安裝套件
```powershell
pip install -r .\setting\requirements.txt
```

### 3. 設定 API Key
請把必要金鑰放在：
- `setting/.env`

目前常用到的包含：
- `FRED_API_KEY`

## 範例指令
### 跑全部 8 大金融分類
```powershell
python .\main.py
```

### 只跑部分分類
```powershell
python .\main.py --categories rate,macro,fx
```

### 單獨跑 FRED 批次模組
```powershell
python .\module\download_fred_data.py --tasks-file .\fred_tasks.json --out-dir .\data
```

### 單獨跑股市指數
```powershell
python .\module\download_equity_index.py
```

### 單獨跑個股
```powershell
python .\module\download_equities.py
```

## 輸出範例
### raw
- `data/raw/fred/FEDFUNDS.csv`
- `data/raw/yfinance/equity_index_GSPC.csv`
- `data/raw/yfinance/equities_NVDA.csv`
- `data/raw/binance/BTCUSDT_spot_1d.csv`

### 標準化後
- `data/rate/fred_FEDFUNDS.csv`
- `data/macro/fred_CPIAUCSL.csv`
- `data/equity_index/GSPC.csv`
- `data/equities/NVDA.csv`
- `data/crypto/binance_BTCUSDT.csv`

### logs
- `data/logs/rate_download_log.csv`
- `data/logs/macro_download_log.csv`
- `data/logs/fred_download_failures.csv`
- `data/logs/fred_observations_manifest.csv`

## 備註
- `download_marco.py` 與 `download_commoities.py` 目前沿用你現有檔名，未額外更名。
- 目前設計是「模組各自下載並各自標準化」，`main.py` 只做協調。
- 後續若有 bug，直接重跑覆蓋即可，不保留舊版本備份。

## 上傳 GitHub
如果你已經在 GitHub 建好空的 repository，可以直接在專案根目錄執行：

```powershell
git add .
git commit -m "v1"
git remote add origin <你的 GitHub repo URL>
git push -u origin main
```

第一次上傳前，建議先再確認一次：
- `.venv/` 沒有被追蹤
- `setting/.env` 沒有被追蹤
- `data/` 底下只有 `README.md` 會被追蹤，其餘生成資料都會被忽略
