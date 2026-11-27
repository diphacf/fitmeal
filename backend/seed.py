"""Nạp mock_data/*.csv vào DB nếu DB còn trống. Chạy tay: python -m backend.seed"""
import csv
import json
import logging
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import JSON, func, inspect, select, text
from sqlalchemy.orm import Session

from backend import models
from backend.database import Base, engine

MOCK_DIR = Path(__file__).resolve().parent.parent / "mock_data"
TABLES = ("users", "meals", "coupons", "subscriptions", "orders", "order_items", "reviews", "feedbacks")


def parse(column, value: str):
    if value == "":
        return None
    if isinstance(column.type, JSON):
        return json.loads(value)
    kind = column.type.python_type
    if kind is bool:
        return value == "True"
    if kind is datetime:
        return datetime.fromisoformat(value)
    if kind is date:
        return date.fromisoformat(value)
    return kind(value)


def load_table(conn, name: str):
    table = Base.metadata.tables[name]
    with open(MOCK_DIR / f"{name}.csv", encoding="utf-8", newline="") as f:
        rows = [{c.name: parse(c, row[c.name]) for c in table.columns if c.name in row} for row in csv.DictReader(f)]
    conn.execute(table.insert(), rows)
    if conn.dialect.name == "postgresql" and "id" in table.columns:
        conn.execute(text(f"SELECT setval(pg_get_serial_sequence('{name}','id'), (SELECT MAX(id) FROM {name}))"))


def schema_outdated() -> bool:
    """DB đã có bảng nhưng thiếu bảng hoặc cột so với models.py (ví dụ Neon tạo từ bản cũ)."""
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    if not existing & set(Base.metadata.tables):
        return False  # DB trống: create_all là đủ
    for table in Base.metadata.sorted_tables:
        if table.name not in existing:
            return True
        if {c.name for c in table.columns} - {c["name"] for c in inspector.get_columns(table.name)}:
            return True
    return False


def seed_if_empty() -> bool:
    # ponytail: chưa dùng Alembic; dữ liệu đều là mock nên schema cũ thì xóa và nạp lại.
    # Khi có dữ liệu thật cần giữ, thay bằng migration (alembic revision --autogenerate).
    if schema_outdated():
        logging.getLogger("uvicorn.error").warning("Schema DB cũ hơn models.py: xóa bảng và nạp lại mock data")
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        if db.scalar(select(func.count()).select_from(models.Meal)):
            return False
    with engine.begin() as conn:
        for name in TABLES:
            load_table(conn, name)
    return True


if __name__ == "__main__":
    print("Đã nạp mock data." if seed_if_empty() else "DB đã có dữ liệu, không nạp lại.")
