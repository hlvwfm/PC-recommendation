"""Chuẩn bị MySQL và chạy Alembic."""
from alembic import command
from alembic.config import Config
from backend.app.database import ROOT, ensure_database


def prepare() -> None:
    ensure_database()
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")


if __name__ == "__main__":
    prepare()
