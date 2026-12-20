"""同步 TaiwanStockInfo 至 Supabase taiwanstockinfo。"""

import os
import sys
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from stock_strategies.taiwan_stock_info import sync_taiwan_stock_info


REQUIRED_ENV = ["FINMIND_TOKEN", "SUPABASE_URL", "SUPABASE_SERVICE_KEY"]


def main():
    missing = [k for k in REQUIRED_ENV if not os.environ.get(k)]
    if missing:
        print(f"缺少必要環境變數: {missing}", file=sys.stderr)
        sys.exit(1)

    print(f"[{datetime.now()}] 同步 TaiwanStockInfo...")
    result = sync_taiwan_stock_info()
    print(f"  完成：寫入 {result['rows']} 筆")


if __name__ == "__main__":
    main()
