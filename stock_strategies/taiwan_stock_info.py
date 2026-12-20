"""TaiwanStockInfo 同步：從 FinMind 抓取並寫入 Supabase taiwanstockinfo。"""

from __future__ import annotations

import pandas as pd

from .cache import fetch_finmind_cached
from . import sheet

DATASET = "TaiwanStockInfo"
TABLE = "taiwanstockinfo"
COLUMNS = ["stock_id", "industry_type", "name", "market_type", "update_date"]


def fetch_taiwan_stock_info_raw() -> pd.DataFrame:
    return fetch_finmind_cached(DATASET, "", "1990-01-01", fresh_days=7)


def _clean_text(value) -> str | None:
    if pd.isna(value) or str(value).strip() == "":
        return None
    return str(value).strip()


def build_rows(df: pd.DataFrame) -> list[dict[str, object]]:
    if df.empty:
        return []
    renamed = df.rename(columns={
        "industry_category": "industry_type",
        "stock_name": "name",
        "type": "market_type",
        "date": "update_date",
    })
    missing = [c for c in COLUMNS if c not in renamed.columns]
    if missing:
        raise ValueError(f"TaiwanStockInfo 缺少欄位: {missing}")

    grouped: dict[str, dict[str, object]] = {}
    for _, row in renamed[COLUMNS].iterrows():
        stock_id = _clean_text(row.get("stock_id"))
        if not stock_id:
            continue
        item = grouped.setdefault(stock_id, {
            "stock_id": stock_id,
            "industry_type": [],
            "name": None,
            "market_type": None,
            "update_date": "1900-01-01",
        })

        industry = _clean_text(row.get("industry_type"))
        industries = item["industry_type"]
        assert isinstance(industries, list)
        if industry and industry not in industries:
            industries.append(industry)

        for col in ("name", "market_type"):
            if item[col] is None:
                item[col] = _clean_text(row.get(col))

        update_date = _clean_text(row.get("update_date"))
        if update_date and str(item["update_date"]) < update_date:
            item["update_date"] = update_date

    rows: list[dict[str, object]] = []
    for stock_id in sorted(grouped):
        item = grouped[stock_id]
        industries = item["industry_type"]
        assert isinstance(industries, list)
        item["industry_type"] = sorted(industries)
        rows.append(item)
    return rows


def _delete_all() -> None:
    # PostgREST DELETE 需要 filter；stock_id 是主鍵文字欄，not.is.null 可涵蓋全表。
    sheet._request("DELETE", TABLE, params={"stock_id": "not.is.null"})


def _insert_rows(rows: list[dict[str, object]], batch_size: int = 500) -> None:
    for i in range(0, len(rows), batch_size):
        sheet._request("POST", TABLE, payload=rows[i:i + batch_size])


def sync_taiwan_stock_info() -> dict[str, int]:
    df = fetch_taiwan_stock_info_raw()
    rows = build_rows(df)
    _delete_all()
    if rows:
        _insert_rows(rows)
    return {"rows": len(rows)}
