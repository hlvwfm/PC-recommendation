"""Cấu hình MySQL và session dùng chung cho API, ETL và Alembic."""
import os
import re
from pathlib import Path
from collections.abc import Iterator

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
MODE = os.getenv("APP_MODE", "demo").lower()
if MODE not in {"demo", "live"}:
    raise ValueError("APP_MODE phải là demo hoặc live.")
DB_NAME = os.getenv("DB_NAME", "pc_insight_ai")
if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,63}", DB_NAME):
    raise ValueError("Tên cơ sở dữ liệu MySQL không hợp lệ.")
URL_MYSQL = URL.create(
    "mysql+pymysql", username=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", "123456789"),
    host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", "3306")),
    database=DB_NAME, query={"charset": "utf8mb4"},
)
engine = create_engine(URL_MYSQL, pool_pre_ping=True, pool_recycle=1800)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """Metadata ORM."""


def ensure_database() -> None:
    """Chỉ tạo database khi chưa có và tài khoản có quyền."""
    from sqlalchemy.exc import OperationalError
    try:
        with engine.connect():
            return
    except OperationalError as exc:
        if exc.orig.args[0] != 1049:
            raise
    admin = create_engine(URL_MYSQL.set(database="mysql"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            connection.execute(text(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"))
    finally:
        admin.dispose()


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
