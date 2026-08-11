"""Setup engine + session SQLAlchemy 2.0."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from . import config

engine = create_engine(config.DATABASE_URL, echo=False, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    """Dependency FastAPI: satu session per request, ditutup otomatis."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def buat_semua_tabel() -> None:
    """Bikin tabel yang belum ada.

    Cukup untuk prototipe. Kalau nanti skema berubah setelah ada data
    sungguhan, ganti ke Alembic — `create_all` tidak melakukan migrasi,
    hanya membuat tabel yang belum ada.
    """
    from . import models  # noqa: F401 — registrasi model ke metadata

    Base.metadata.create_all(bind=engine)
