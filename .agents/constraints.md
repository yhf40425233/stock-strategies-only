# 關鍵約束

## GitHub Actions 排程

- 只執行 `.github/workflows/` 下的檔；根目錄 `daily.yml`、`premarket.yml` 只是範本，改它們不影響排程。
- 五個 secrets（`FINMIND_TOKEN`、`TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID`、`GOOGLE_SHEET_ID`、`GOOGLE_CREDS_JSON`）必須放 **Secrets**；workflow 讀的是 `secrets.*`，放 Variables 讀不到。

## API 選股任務（`api/services/runs.py`）

- job 狀態是 process-local：只能單一 uvicorn worker，多 worker 或重啟會丟失任務進度——已知設計邊界，不要「順手」加 infra。

## 策略檔（`strategies/<id>.json`）

- schema 見 `strategies/SCHEMA.md`；三項評分權重合計必須 = 1。
- 寫入走 `stock_strategies/loader.py` 的原子寫入（tmp + fsync + 鎖）；改 loader 要保留這些防護，並同步更新 `tests/test_loader.py` 等回歸測試。

## FinMind 與測試

- 免費額度約 600 req/hr；快取在 `.cache/finmind`（parquet，已 gitignore），節流在 `stock_strategies/cache.py`。
- 測試不得打真 API——`tests/conftest.py` 已自動隔離快取目錄與 token，新增測試沿用此模式。
- `pyproject.toml` 有 `live` marker（`-m live` 觸發真實 FinMind 整合測試），預設 `addopts` 已排除；目前沒有任何測試標記 live，單元測試一律 mock。
- 要驗證真實因子計算：README「怎麼測」段落的 `build_context('2330', ...)` 範例（需 `.env` 的 `FINMIND_TOKEN`）。
