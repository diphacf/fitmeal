"""Kéo dữ liệu từ DB vận hành sang DuckDB schema raw. Chạy: python data_platform/dlt_pipeline.py"""
import os
from pathlib import Path

import dlt
import sqlalchemy
from dlt.sources.sql_database import sql_database
from dotenv import load_dotenv

load_dotenv()

TABLES = ["users", "meals", "subscriptions", "orders", "order_items", "reviews", "feedbacks"]
DUCKDB_PATH = os.getenv("DUCKDB_PATH", "./data/fitmeal_warehouse.duckdb")


def drop_password_column(table):
    """Mật khẩu đã băm không có lý do gì nằm trong kho phân tích: bỏ cột ngay khi đọc bảng."""
    if table.name == "users":
        table._columns.remove(table.columns["password_hash"])
    return table


def run() -> None:
    Path(DUCKDB_PATH).parent.mkdir(parents=True, exist_ok=True)
    credentials = os.getenv("DATABASE_URL") or "sqlite:///./fitmeal_dev.db"
    credentials = credentials.replace("postgresql://", "postgresql+psycopg2://", 1)  # SQLAlchemy 2.1 mặc định psycopg 3
    missing = set(TABLES) - set(sqlalchemy.inspect(sqlalchemy.create_engine(credentials)).get_table_names())
    if missing:
        raise SystemExit(f"DB nguồn chưa có bảng {sorted(missing)}: chạy python -m backend.seed hoặc mở website một lần.")
    source = sql_database(credentials=credentials, table_names=TABLES, table_adapter_callback=drop_password_column)
    pipeline = dlt.pipeline(pipeline_name="fitmeal", destination=dlt.destinations.duckdb(DUCKDB_PATH), dataset_name="raw")
    print(pipeline.run(source, write_disposition="replace"))


if __name__ == "__main__":
    run()
