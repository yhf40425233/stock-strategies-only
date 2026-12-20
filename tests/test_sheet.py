"""storage 層單元測試：不打真實網路，只檢查 PostgREST 請求與回傳格式。"""

import json

import pytest
import requests

from stock_strategies import sheet


class FakeResponse:
    def __init__(self, data, status_code=200, text=""):
        self._data = data
        self.content = json.dumps(data).encode()
        self.status_code = status_code
        self.text = text
        self.reason = "OK" if status_code < 400 else "Error"
        self.url = "https://example.supabase.co/rest/v1/test"

    def json(self):
        return self._data


@pytest.fixture
def api(monkeypatch):
    calls = []
    replies = []
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co/")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "test-key")

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return FakeResponse(replies.pop(0) if replies else [])

    monkeypatch.setattr(sheet.requests, "request", fake_request)
    return calls, replies


def test_request_error_includes_supabase_body(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "test-key")
    body = '{"message":"permission denied for table watchlist"}'
    monkeypatch.setattr(
        sheet.requests, "request",
        lambda *args, **kwargs: FakeResponse({}, 403, body),
    )
    with pytest.raises(requests.HTTPError, match="permission denied for table watchlist"):
        sheet.read_watchlist()


def test_read_watchlist_joins_taiwanstockinfo(api):
    calls, replies = api
    replies.append([{"stock_id": "2330", "enabled": True}])
    replies.append([{
        "stock_id": "2330", "name": "台積電", "industry_type": ["半導體業", "電子工業"],
        "market_type": "twse", "update_date": "2024-01-01",
    }])
    rows = sheet.read_watchlist()

    assert rows == [{
        "stock_id": "2330",
        "enabled": True,
        "name": "台積電",
        "industry_type": ["半導體業", "電子工業"],
        "market_type": "twse",
        "update_date": "2024-01-01",
    }]
    method, url, kw = calls[0]
    assert (method, url) == ("GET", "https://example.supabase.co/rest/v1/watchlist")
    assert kw["params"]["select"] == "stock_id,enabled"
    assert kw["params"]["enabled"] == "eq.true"
    _, url2, kw2 = calls[1]
    assert url2.endswith("/taiwanstockinfo")
    assert kw2["params"]["stock_id"] == "in.(2330)"


def test_append_signals_maps_columns(api):
    calls, _ = api
    sheet.append_signals([])
    assert calls == []

    sheet.append_signals([{
        "date": "2026-12-19", "stock_id": "2330", "action": "BUY",
        "signal_score": 80, "risk_reward_ratio": 1.25,
        "position_size_pct": 10, "risk_notes": ["停損 8%"],
        "components": {"backtest_winrate": 60, "tech_signals": ["突破"]},
    }])
    row = calls[0][2]["json"][0]
    assert calls[0][2]["headers"]["Prefer"] == "resolution=merge-duplicates"
    assert row["rr_ratio"] == 1.25
    assert row["position_pct"] == 10
    assert row["tech_signals"] == "突破"
    assert row["risk_notes"] == "停損 8%"
    assert row["entry_price"] is None  # 空值不寫成 decimal
    assert row["winrate"] == 60
    assert row["samples"] is None
    assert set(row) == set(sheet.SIGNAL_COLUMNS)


def test_read_latest_signals_newest_first(api):
    calls, replies = api
    replies.append([{"date": "2026-12-19"}, {"date": "2026-12-18"}])
    rows = sheet.read_latest_signals(5)

    assert [r["date"] for r in rows] == ["2026-12-19", "2026-12-18"]
    assert calls[0][2]["params"]["order"] == "date.desc,stock_id.asc"
    assert calls[0][2]["params"]["limit"] == "5"


def test_add_to_watchlist_statuses(api):
    calls, replies = api
    replies.append([{"stock_id": "2330", "enabled": True}])
    assert sheet.add_to_watchlist("2330")["status"] == "exists"
    assert len(calls) == 1

    replies.append([{"stock_id": "2330", "enabled": False}])
    assert sheet.add_to_watchlist("2330")["status"] == "reenabled"
    assert calls[-1][0] == "PATCH"
    assert calls[-1][2]["json"] == {"enabled": True}

    replies.append([])
    assert sheet.add_to_watchlist("2308")["status"] == "added"
    assert calls[-1][0] == "POST"
    assert calls[-1][2]["json"] == [{"stock_id": "2308", "enabled": True}]


def test_remove_from_watchlist(api):
    calls, replies = api
    replies.append([])
    assert sheet.remove_from_watchlist("9999")["status"] == "not_found"
    assert len(calls) == 1

    replies.append([{"stock_id": "2330"}])
    assert sheet.remove_from_watchlist("2330")["status"] == "disabled"
    assert calls[-1][2]["json"] == {"enabled": False}


def test_write_performance_clears_then_inserts(api):
    calls, _ = api
    sheet.write_performance([])
    assert calls == []  # 空資料不必清空再寫入

    sheet.write_performance([{
        "signal_date": "2026-12-19", "stock_id": "2330",
        "entry_close": "100.5", "t5_date": "", "t5_ret": "1.5",
    }])
    assert [c[0] for c in calls] == ["DELETE", "POST"]
    assert calls[0][2]["params"]["signal_date"] == "neq.1900-01-01"
    row = calls[-1][2]["json"][0]
    assert row["signal_date"] == "2026-12-19"
    assert row["entry_close"] == 100.5
    assert row["t5_date"] is None
    assert row["t5_ret"] == 1.5
    assert row["status"] is None  # 空字串寫成 NULL
    assert set(row) == set(sheet.PERFORMANCE_HEADERS)


def test_write_performance_skips_rows_without_primary_key(api):
    calls, _ = api
    sheet.write_performance([{"signal_date": "", "stock_id": "2330"}])
    assert calls == []
