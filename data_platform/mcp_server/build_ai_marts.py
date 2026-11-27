"""Copy CHỈ các bảng fct_* sang file riêng cho AI: không có users, email, SĐT, địa chỉ (rủi ro R4).
Chạy: python data_platform/mcp_server/build_ai_marts.py"""
import os

import duckdb
from dotenv import load_dotenv

load_dotenv()


def build() -> list[str]:
    source = os.getenv("DUCKDB_PATH", "./data/fitmeal_warehouse.duckdb")
    target = os.getenv("DUCKDB_AI_PATH", "./data/fitmeal_ai_marts.duckdb")
    if os.path.exists(target):
        os.remove(target)
    with duckdb.connect(target) as con:
        con.execute(f"ATTACH '{source.replace(chr(39), chr(39) * 2)}' AS warehouse (READ_ONLY)")  # ATTACH không nhận tham số
        tables = [row[0] for row in con.execute(
            "SELECT table_name FROM duckdb_tables() WHERE database_name = 'warehouse' AND schema_name = 'main' "
            "AND table_name LIKE 'fct\\_%' ESCAPE '\\'").fetchall()]
        for table in tables:
            con.execute(f'CREATE TABLE "{table}" AS SELECT * FROM warehouse.main."{table}"')
        con.execute("DETACH warehouse")
    return tables


if __name__ == "__main__":
    print("Đã tạo AI marts:", build())
