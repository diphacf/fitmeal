import json
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

# ponytail: chưa có Postgres (máy chưa cài Docker) thì dùng SQLite để chạy thử; deploy luôn đặt DATABASE_URL
DATABASE_URL = os.getenv("DATABASE_URL") or "sqlite:///./fitmeal_dev.db"
# SQLAlchemy 2.1 mặc định dùng driver psycopg 3; dự án cài psycopg2 theo requirements
DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
# Lưu JSON giữ nguyên tiếng Việt để tìm kiếm theo nguyên liệu chạy được trên cả SQLite
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=300, connect_args=connect_args,
                       json_serializer=lambda value: json.dumps(value, ensure_ascii=False))
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
