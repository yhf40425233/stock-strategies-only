# 本機開發與環境變數

## 開發伺服器（兩個 terminal）

```bash
# 後端（專案根目錄）；--reload-include '*.py' 是必要的：
# 否則存策略 JSON 會重啟 server，把執行中的 /api/runs 任務切斷
uv run uvicorn api.main:app --reload --reload-include '*.py' --port 8000

# 前端
cd web && npm run dev
```

## 環境變數

- 根目錄 `.env`（範本 `.env.example`）：`FINMIND_TOKEN`、`TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID`、`GOOGLE_SHEET_ID`、`GOOGLE_CREDS_JSON`；`GEMINI_API_KEY` 可選（AI 生策略用）。
- `web/.env.local`：設 `NEXT_PUBLIC_API_BASE=http://localhost:8000` 讓前端直連後端；預設走 Next.js rewrite 代理到 :8000，長請求可能被 proxy 中斷。
