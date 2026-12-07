"""Konfigurasi bersama pytest.

Menyambungkan dua direktori ke sys.path supaya modul di bawahnya bisa diimpor
tanpa memasangnya sebagai paket:

1. Root backend/ — supaya `from crawler...` dan `from app...` bekerja persis
   seperti saat dijalankan lewat `jalankan_crawler.py`.
2. AI/ — bukan paket pip, disambung dengan pola yang SAMA seperti
   `crawler/pipeline_harian.py::_muat_summarizer()`, supaya
   `from summarizer.schema import ...` bekerja tanpa duplikasi logika.

Test di sini HANYA menguji fungsi murni (tanpa database, tanpa jaringan).
Karena itu `app.models` yang butuh SQLAlchemy tetap bisa diimpor (dependensi
sudah terpasang), tapi tidak ada fixture koneksi database di sini — lihat
`crawler/uji_filter.py` untuk regresi yang memang butuh data nyata.
"""

from __future__ import annotations

import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_AI_DIR = _BACKEND_DIR.parent / "AI"

for _p in (_BACKEND_DIR, _AI_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


# ---------------------------------------------------------------------------
# Fixture tes auth/peran (backend/tests/test_auth_peran.py)
#
# Beda dari fixture di atas: bagian ini SENGAJA memakai database (SQLite
# in-memory, bukan PostgreSQL sungguhan) dan TestClient, untuk menguji
# gerbang peran end-to-end lewat HTTP, bukan cuma fungsi murni. Aman karena
# app/models.py hanya memakai tipe SQLAlchemy generik (JSON, bukan JSONB
# Postgres eksplisit), jadi Base.metadata.create_all bekerja sama persis di
# SQLite.
# ---------------------------------------------------------------------------

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture()
def rahasia_uji(monkeypatch):
    """Kunci JWT tetap untuk tes, terlepas dari isi backend/.env mesin ini.

    app.auth._rahasia() gagal keras (RuntimeError) kalau JWT_SECRET kosong
    atau masih nilai bawaan "ganti-dengan..." — tes harus jalan sama di
    mesin mana pun (termasuk CI yang belum punya .env), bukan bergantung
    pada isi .env developer.
    """
    monkeypatch.setattr("app.config.JWT_SECRET", "rahasia-tes-tidak-untuk-produksi")


@pytest.fixture()
def db_uji(rahasia_uji):
    """Session SQLAlchemy ke SQLite in-memory, tabel dibuat ulang tiap tes.

    StaticPool + check_same_thread=False: TestClient FastAPI menjalankan
    request di thread lain dari thread tes, dan SQLite in-memory bawaan
    hanya hidup selama satu koneksi — StaticPool membuat satu koneksi
    dipakai bersama sepanjang hidup engine ini.
    """
    from app.database import Base

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionUji = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = SessionUji()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def klien(db_uji, monkeypatch):
    """TestClient FastAPI dengan get_db diarahkan ke db_uji (SQLite), bukan
    PostgreSQL sungguhan — tes auth tidak boleh menyentuh database asli.
    """
    from app.database import get_db
    from app.main import app

    def _get_db_uji():
        yield db_uji

    app.dependency_overrides[get_db] = _get_db_uji

    # tambah_berita() menjadwalkan _jalankan_ai() lewat BackgroundTasks, yang
    # TestClient jalankan SINKRON setelah respons dikirim, di thread yang
    # sama. _jalankan_ai() memakai SessionLocal()-nya SENDIRI (baca
    # docstringnya di routers/admin.py) yang menunjuk ke PostgreSQL
    # sungguhan, BUKAN db_uji SQLite di atas — jadi tanpa stub ini, tiap tes
    # yang menambah berita diam-diam mencoba memproses lewat pipeline AI
    # nyata (Ollama) dan menunggu sampai timeout jaringan. Tes gerbang peran
    # tidak peduli apakah AI-nya jalan, jadi diganti no-op.
    import app.routers.admin as admin_router

    monkeypatch.setattr(admin_router, "_jalankan_ai", lambda berita_id: None)

    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def buat_negara_idn(db):
    """Seed satu baris Negara (IDN) untuk tes yang menambah berita lewat
    endpoint /api/admin/berita — endpoint itu memvalidasi negara_kode
    terhadap tabel negara, jadi tes tambah-berita butuh baris ini ada.
    """
    from app.models import Negara

    ada = db.get(Negara, 1)
    if ada is not None:
        return ada
    negara = Negara(
        nama="Indonesia", kode_iso="IDN", koordinat_lat=-2.5, koordinat_lng=118.0
    )
    db.add(negara)
    db.commit()
    return negara


def buat_user(db, username: str, role: str, aktif: bool = True):
    """Helper: buat satu akun uji dengan password hash SUNGGUHAN.

    Password teks polos untuk tes login adalah `username + "-sandi"` —
    dipanggil terpisah oleh test yang butuh login sungguhan lewat endpoint,
    supaya password test tidak perlu diteruskan sebagai argumen tambahan.
    """
    from app.auth import hash_password
    from app.models import User

    user = User(
        username=username,
        password_hash=hash_password(f"{username}-sandi"),
        role=role,
        aktif=aktif,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
