# AGENTS.md

Always load the global AGENTS.md if it exists.

台股每日選股系統（FastAPI + Next.js + GitHub Actions 排程）。文件與註解一律 zh-TW。

## 三條執行線

- `main.py` — 收盤後 14:30 選股 + Telegram 推播（穩定版，改動須保守）
- `premarket.py` — 08:00 夜盤盤前快報
- `api/main.py`（:8000）+ `web/`（:3000）— 策略庫 Web UI

**V3.4 新引擎**（`stock_strategies/context.py`、`factors/`、`loader.py`）尚未接上 `main.py` runtime——不要把未完成的 V3.4 功能接進生產路徑。規格與計畫在 `docs/superpowers/`。

## 命令

```bash
uv sync                          # 安裝依賴；改依賴後連同 uv.lock 一起 commit
uv run pytest -q                 # 全部 Python 測試（不需 token、不打網路）
uv run pytest tests/test_runs.py::test_name -q   # 單一測試

cd web && npm ci                 # 前端依賴（用 npm ci，不是 npm install）
npm test                         # vitest（jsdom）
npm run check                    # = next typegen && tsc --noEmit（這就是 lint；Python 無 linter/formatter）
npm run build                    # production build
```

提交前驗證（同 `.github/workflows/ci.yml`）：`uv run pytest -q` → `cd web && npm test && npm run check && npm run build`。CI 用 `uv sync --frozen`，lock 與 pyproject 不同步會直接失敗。

## 詳細指引

- [本機開發與環境變數](.agents/local-dev.md)
- [關鍵約束：排程、secrets、job 狀態、策略檔、快取與測試隔離](.agents/constraints.md)

## 文件地圖

- `README.md` — 使用者部署、策略解析、夜盤快報（篇幅大，改動前先 grep 定位段落）
- `strategies/SCHEMA.md` — 策略 JSON 欄位定義
- `web/README.md` — 前端頁面與環境變數
- `docs/plans/` — 歷史 handoff 與優化計畫（含已驗證的測試基線）
