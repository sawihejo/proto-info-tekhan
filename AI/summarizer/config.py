"""Konfigurasi terpusat: kredensial, pilihan model, dan path direktori."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Muat .env dari root folder AI/ (satu level di atas file ini)
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
INPUT_DIR = DATA_DIR / "input"
OUTPUT_DIR = DATA_DIR / "output"

# Pemilihan model mengikuti brief: tier murah untuk klasifikasi/filter,
# tier lebih kuat untuk ekstraksi fakta + penyusunan ringkasan inti.
# Keduanya tersedia di free tier Gemini API.
MODEL_KLASIFIKASI = os.getenv("MODEL_KLASIFIKASI", "gemini-3.5-flash-lite")
MODEL_RINGKASAN = os.getenv("MODEL_RINGKASAN", "gemini-3.6-flash")

# Temperature rendah untuk tugas faktual (klasifikasi & ekstraksi), sedikit
# lebih tinggi untuk penulisan ringkasan supaya bahasanya tidak kaku.
TEMPERATURE_FAKTUAL = 0.2
TEMPERATURE_RINGKASAN = 0.6


def get_api_key() -> str:
    """Ambil API key, dengan pesan error yang jelas kalau belum diisi."""
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY belum diset. Salin .env.example menjadi .env, lalu isi "
            "API key yang bisa diambil gratis di https://aistudio.google.com/apikey"
        )
    return key


def ensure_dirs() -> None:
    """Buat direktori data kalau belum ada."""
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
