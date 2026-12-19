"""讀寫 Supabase（PostgREST）的 watchlist / signals / performance。

為維持呼叫端相容，函式簽章與回傳的扁平 dict 格式沿用舊 Google Sheet 版本。
signals / performance 的日期用 date、數值用 decimal，其餘欄位沿用字串語意。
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
    """把 Sheet 的空值轉成 NULL；數字字串轉成數值，其餘保留原值。"""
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
        # Supabase 的 403 body 會指明是哪張表缺 GRANT，直接帶出來比較好查
        raise requests.HTTPError(
            f"{resp.status_code} {resp.reason} {resp.url} | {resp.text[:500]}",
            response=resp,
        )
    return resp.json() if resp.content else []


def read_watchlist() -> list[dict]:
    """從 watchlist 表讀取已啟用的股票清單"""
    return _request(
        "GET", "watchlist",
        params={"select": "*", "enabled": "eq.true"},
        prefer="",
    )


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
    # PK 是 (date, stock_id)：同日重跑要覆蓋，不能 append
    _request(
        "POST", "signals", payload=rows,
        prefer="resolution=merge-duplicates",
    )


def add_to_watchlist(stock_id: str, name: str = "") -> dict:
    """加一檔到 watchlist；已停用則重新啟用，已啟用則不重複加。"""
    sid = str(stock_id).strip()
    rows = _request(
        "GET", "watchlist",
        params={"select": "*", "stock_id": f"eq.{sid}"},
        prefer="",
    )
    if rows:
        row = rows[0]
        result = {
            "status": "exists" if row.get("enabled") else "reenabled",
            "stock_id": sid,
            "name": row.get("name") or name,
        }
        if not row.get("enabled"):
            _request(
                "PATCH", "watchlist",
                params={"stock_id": f"eq.{sid}"},
                payload={"enabled": True},
            )
        return result

    _request(
        "POST", "watchlist",
        payload=[{"stock_id": sid, "name": name, "enabled": True,
                  "category": ""}],
    )
    return {"status": "added", "stock_id": sid, "name": name}


def remove_from_watchlist(stock_id: str) -> dict:
    """把 watchlist 該 stock_id 停用（軟刪除，保留歷史）"""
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
    """讀最近 N 筆訊號（最新在最前；還沒跑過則回空 list）"""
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
    """讀取全部成績單追蹤紀錄"""
    return _request(
        "GET", "performance",
        params={"select": "*", "order": "signal_date.asc,stock_id.asc"},
        prefer="",
    )


def write_performance(records: list[dict]):
    """整張 performance 表清空重寫（紀錄數不多，效率 OK）"""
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
