import pandas as pd

from stock_strategies import taiwan_stock_info


def test_build_rows_groups_multiple_industries_per_stock():
    raw = pd.DataFrame({
        "industry_category": ["半導體業", "其他", "電子工業", "半導體業"],
        "stock_id": ["2330", "00878", "2330", "2330"],
        "stock_name": ["台積電", "國泰永續高股息", "台積電", "台積電"],
        "type": ["twse", "twse", "twse", "twse"],
        "date": ["1994-09-05", "2020-07-20", "1994-09-05", "1994-09-06"],
    })

    rows = taiwan_stock_info.build_rows(raw)

    assert rows == [
        {
            "stock_id": "00878",
            "industry_type": ["其他"],
            "name": "國泰永續高股息",
            "market_type": "twse",
            "update_date": "2020-07-20",
        },
        {
            "stock_id": "2330",
            "industry_type": ["半導體業", "電子工業"],
            "name": "台積電",
            "market_type": "twse",
            "update_date": "1994-09-06",
        },
    ]


def test_sync_taiwan_stock_info_writes_supabase(monkeypatch):
    raw = pd.DataFrame({
        "industry_category": ["半導體業"],
        "stock_id": ["2330"],
        "stock_name": ["台積電"],
        "type": ["twse"],
        "date": ["1994-09-05"],
    })
    calls = []

    monkeypatch.setattr(taiwan_stock_info, "fetch_taiwan_stock_info_raw", lambda: raw)
    monkeypatch.setattr(taiwan_stock_info.sheet, "_request", lambda *a, **k: calls.append((a, k)) or [])

    result = taiwan_stock_info.sync_taiwan_stock_info()

    assert result["rows"] == 1
    assert calls[0][0] == ("DELETE", "taiwanstockinfo")
    assert calls[1][0] == ("POST", "taiwanstockinfo")
    assert calls[1][1]["payload"] == [{
        "stock_id": "2330",
        "industry_type": ["半導體業"],
        "name": "台積電",
        "market_type": "twse",
        "update_date": "1994-09-05",
    }]
