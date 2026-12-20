"""讀寫 Supabase（PostgREST）的 watchlist / signals / performance。

外部呼叫點維持相容，方法名稱與回傳的基本 dict 格式沿用 Google Sheet 時期。
signals / performance 欄位使用 date、數值用 decimal，其餘欄位仍用字串語意。
"""

import os

import requests


SIGNAL_COLUMNS = [
    "date", "stock_id", "name", "action", "signal_score",
    "entry_price", "stop_loss_price", "target_price",
    "rr_ratio", "position_pct", "winrate", "samples",
    "tech_signals", "risk_notes",
]

PERFORMANCE_HEADERS = [
    "signal_date", "stock_id", "name", "entry_close", "entry_open",
    "t5_date", "t5_close", "t5_ret",
    "t10_date", "t10_close", "t10_ret",
    "t20_date", "t20_close", "t20_ret",
    "hit_target", "hit_stop", "status",
]


NUMERIC_COLUMNS = {
    "signal_score", "entry_price", "stop_loss_price", "target_price",
    "rr_ratio", "position_pct", "winrate", "samples",
    "entry_close", "entry_open",
    "t5_close", "t5_ret", "t10_close", "t10_ret", "t20_close", "t20_ret",
}


def _cell(value, column: str):
    """把 Sheet 時期的空值轉成 NULL；數字字串轉成數值，其餘保留原值。"""
    if value is None or str(value).strip() == "":
        return None
    if column in NUMERIC_COLUMNS and isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return value


def _request(method: str, table: str, *, params: dict | None = None,
             payload=None, prefer: str = "return=minimal"):
    url = f"{os.environ['SUPABASE_URL'].rstrip('/')}/rest/v1/{table}"
    key = os.environ["SUPABASE_SERVICE_KEY"]
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    if prefer:
        headers["Prefer"] = prefer
    resp = requests.request(
        method, url, headers=headers, params=params, json=payload, timeout=30
    )
    if resp.status_code >= 400:
        # Supabase 的 403 body 會帶出真正原因（常見是沒 GRANT），直接帶出來方便查。
        raise requests.HTTPError(
            f"{resp.status_code} {resp.reason} {resp.url} | {resp.text[:500]}",
            response=resp,
        )
    return resp.json() if resp.content else []


def _read_taiwanstockinfo(stock_ids: list[str]) -> dict[str, dict]:
    if not stock_ids:
        return {}
    rows = _request(
        "GET", "taiwanstockinfo",
        params={
            "select": "stock_id,name,industry_type,market_type,update_date",
            "stock_id": f"in.({','.join(stock_ids)})",
        },
        prefer="",
    )
    return {str(r["stock_id"]): r for r in rows if r.get("stock_id")}


def read_watchlist() -> list[dict]:
    """從 watchlist 表讀取已啟用的股票清單，並補上 taiwanstockinfo 顯示欄位。"""
    rows = _request(
        "GET", "watchlist",
        params={"select": "stock_id,enabled", "enabled": "eq.true", "order": "stock_id.asc"},
        prefer="",
    )
    info_by_id = _read_taiwanstockinfo([str(r["stock_id"]) for r in rows if r.get("stock_id")])
    items = []
    for row in rows:
        sid = str(row["stock_id"])
        info = info_by_id.get(sid, {})
        industries = info.get("industry_type") or []
        if not isinstance(industries, list):
            industries = [str(industries)]
        items.append({
            "stock_id": sid,
            "enabled": bool(row.get("enabled", True)),
            "name": info.get("name") or "",
            "industry_type": industries,
            "market_type": info.get("market_type") or "",
            "update_date": info.get("update_date"),
        })
    return items


def append_signals(signals: list[dict]):
    """把結果寫入 signals 表"""
    if not signals:
        return
    rows = []
    for s in signals:
        c = s.get("components", {})
        values = [
            s.get("date", ""),
            s.get("stock_id", ""),
            s.get("name", ""),
            s.get("action", ""),
            s.get("signal_score", ""),
            s.get("entry_price", ""),
            s.get("stop_loss_price", ""),
            s.get("target_price", ""),
            s.get("risk_reward_ratio", ""),
            s.get("position_size_pct", ""),
            c.get("backtest_winrate", ""),
            c.get("backtest_samples", ""),
            ", ".join(c.get("tech_signals", [])),
            " / ".join(s.get("risk_notes", [])),
        ]
        rows.append({
            col: _cell(value, col)
            for col, value in zip(SIGNAL_COLUMNS, values)
        })
    # PK 是 (date, stock_id)：同天重跑要覆寫，不要 append
    _request(
        "POST", "signals", payload=rows,
        prefer="resolution=merge-duplicates",
    )


def add_to_watchlist(stock_id: str) -> dict:
    """加入一檔到 watchlist；已存在則重新啟用，已啟用則不重複新增。"""
    sid = str(stock_id).strip()
    rows = _request(
        "GET", "watchlist",
        params={"select": "stock_id,enabled", "stock_id": f"eq.{sid}"},
        prefer="",
    )
    if rows:
        row = rows[0]
        if not row.get("enabled"):
            _request(
                "PATCH", "watchlist",
                params={"stock_id": f"eq.{sid}"},
                payload={"enabled": True},
            )
            return {"status": "reenabled", "stock_id": sid}
        return {"status": "exists", "stock_id": sid}

    _request("POST", "watchlist", payload=[{"stock_id": sid, "enabled": True}])
    return {"status": "added", "stock_id": sid}


def remove_from_watchlist(stock_id: str) -> dict:
    """將 watchlist 的 stock_id 停用（不刪除，保留歷史）"""
    sid = str(stock_id).strip()
    rows = _request(
        "GET", "watchlist",
        params={"select": "stock_id", "stock_id": f"eq.{sid}"},
        prefer="",
    )
    if not rows:
        return {"status": "not_found", "stock_id": sid}
    _request(
        "PATCH", "watchlist",
        params={"stock_id": f"eq.{sid}"},
        payload={"enabled": False},
    )
    return {"status": "disabled", "stock_id": sid}


def read_latest_signals(limit: int = 50) -> list[dict]:
    """讀最近 N 筆訊號（最新在最前；尚未依題材分組）"""
    return _request(
        "GET", "signals",
        params={
            "select": "*",
            "order": "date.desc,stock_id.asc",
            "limit": str(limit),
        },
        prefer="",
    )


def read_performance() -> list[dict]:
    """讀績效追蹤全表內容"""
    return _request(
        "GET", "performance",
        params={"select": "*", "order": "signal_date.asc,stock_id.asc"},
        prefer="",
    )


def write_performance(records: list[dict]):
    """全量寫回 performance 表（資料不多，效率 OK）"""
    rows = [
        {h: _cell(r.get(h), h) for h in PERFORMANCE_HEADERS}
        for r in records
        if r.get("signal_date") and r.get("stock_id")
    ]
    if not rows:
        return
    # PostgREST 的 DELETE 需要 filter；1900-01-01 不會是真實訊號日
    _request(
        "DELETE", "performance", params={"signal_date": "neq.1900-01-01"}
    )
    _request("POST", "performance", payload=rows)
