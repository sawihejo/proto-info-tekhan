"""Konfigurasi backend: koneksi DB, secret JWT, dan (secara sengaja) akses ke
kredensial AI yang sama dengan modul AI/ — lihat catatan integrasi di
crawler/pipeline_harian.py.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/berita_pertahanan"
)
JWT_SECRET = os.getenv("JWT_SECRET", "")

# Path ke modul AI/ (sibling folder) — dipakai crawler untuk import summarizer
# tanpa duplikasi kode. Lihat crawler/pipeline_harian.py.
AI_DIR = BASE_DIR.parent / "AI"
