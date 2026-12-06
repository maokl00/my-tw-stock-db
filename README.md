# 我的台股分析資料庫

每個交易日晚上自動到**證交所、櫃買中心**抓全市場資料，存進自己的 GitHub repo，再用型態學方法產生分析網頁。不用開電腦、不用付錢、不用申請任何金鑰。

- **資料庫**：上市＋上櫃股票（含 ETF）每日開高低收量、三大法人買賣超、加權指數，一天一個 CSV 檔，放在 `data/`。
- **技術指標**：月線、季線（MA5/10/20/60）、KD(9,3,3)、MACD(12,26,9)、RSI，均線排列。
- **型態學判讀**：波段高低點、頭頭高底底高、N 字底與測量目標、支撐壓力、10 項進場檢查表、多空劇本（依朱家紅、林穎老師型態學的公開教學重點整理）。
- **網頁報告**：自選股每檔一頁（K 線圖、檢查表、近 10 日法人）、全市場篩選（四線多排、投信外資雙買），放在 `docs/`，用 GitHub Pages 打開。

> 本程式只是工具，不構成投資建議，也不會下單。

---

## 安裝（全部在 GitHub 網頁上完成，約 10 分鐘）

### 1. 建立自己的 repo
1. 登入 [GitHub](https://github.com)，右上角「＋」→「New repository」。
2. 名稱例如 `my-tw-stock-db`，選 **Private**（只有自己看得到）或 Public 都可以，按「Create repository」。
3. 在新 repo 頁面點「uploading an existing file」，把這個資料夾**裡面的所有檔案和資料夾**拖進去（包含 `.github` 資料夾），按「Commit changes」。

   > `.github` 是隱藏資料夾，Mac 按 `Cmd + Shift + .`、Windows 在檔案總管「檢視」勾選「隱藏的項目」才看得到。如果拖不進去，可以在 GitHub 上「Add file → Create new file」，檔名輸入 `.github/workflows/daily.yml`，再把內容貼上；`backfill.yml` 同樣做一次。

### 2. 允許自動化寫回 repo
「Settings」→ 左邊「Actions」→「General」→ 最下面「Workflow permissions」選 **Read and write permissions** → 「Save」。

### 3. 第一次補歷史資料
1. 上方「Actions」分頁 → 左邊「補歷史資料（第一次用）」→ 右邊「Run workflow」。
2. 天數預設 400（約一年多），按綠色「Run workflow」。
3. 大約跑 1～2 小時（官方網站有頻率限制，程式每次請求會停 3.5 秒）。跑完 `data/` 和 `docs/` 就會出現。

   > 季線需要 60 個交易日，至少補 100 天以上報告才會完整。

### 4. 打開分析網頁
「Settings」→「Pages」→「Branch」選 `main`、資料夾選 `/docs` →「Save」。等一兩分鐘，頁面上方會出現網址，例如 `https://你的帳號.github.io/my-tw-stock-db/`。

> Private repo 用 GitHub Pages 需要付費方案；免費帳號可以把 repo 改成 Public，或直接在 repo 裡點 `docs/stocks/6239.json` 看結果，也可以把 `docs` 下載到電腦用瀏覽器開 `index.html`。

### 5. 之後每天自動更新
不用做任何事。週一到週五晚上 6:40 左右（台北時間）會自動抓當天資料、更新報告。GitHub 的排程有時會延後幾分鐘到一小時。

---

## 日常使用

- **加減自選股**：編輯 `watchlist.txt`，一行一個代號，存檔後下次更新就會產生報告；想立刻看，到「Actions」→「每日更新台股資料庫」→「Run workflow」。
- **補漏掉的日子**：每次自動更新會檢查最近 5 天，缺的會補上。

## 在自己電腦上跑（選用）

需要 Python 3.10 以上：

```bash
pip install -r requirements.txt
python update.py --backfill 400   # 第一次：補歷史
python update.py                  # 之後：抓今天
python analyze.py                 # 產生 docs/ 報告
python analyze.py 2454 3711       # 只分析指定股票
python -m pytest -q               # 離線測試
```

## 資料格式

| 檔案 | 欄位 |
|---|---|
| `data/prices/2026/2026-12-01.csv` | date, code, name, market（TWSE/TPEx）, open, high, low, close, volume（股） |
| `data/institutional/2026/2026-12-01.csv` | date, code, foreign（外資）, trust（投信）, dealer（自營商）, total（合計），單位：股，正數為買超 |
| `data/index.csv` | date, code（TAIEX）, close |
| `data/stocks.csv` | code, name, market |
| `docs/stocks/<代號>.json` | 每檔的完整分析結果（可以給其他程式或 AI 讀） |

CSV 可以直接用 Excel 開，也可以丟給 Claude 分析。

## 可能遇到的問題

- **Actions 顯示紅色失敗**：點進去看錯誤訊息。最常見的是官方網站暫時擋連線或改了格式，隔天通常會恢復；如果連續幾天都失敗，把錯誤訊息貼給 Claude 修。
- **某天沒有資料**：國定假日、颱風假休市是正常的。
- **上櫃的歷史資料補不到**：櫃買中心部分舊日期可能只回最新一天，程式會自動丟掉日期不符的資料，那幾天就只會有上市股票。

## 資料來源與授權

臺灣證券交易所、財團法人中華民國證券櫃檯買賣中心公開資料。程式碼可自由修改使用。
