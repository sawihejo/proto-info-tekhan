"""Entry point FastAPI.

Jalankan dengan:
    uvicorn app.main:app --reload

Dokumentasi interaktif otomatis di http://localhost:8000/docs
"""

from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import admin, akun, auth, berita, mingguan

app = FastAPI(
    title="API Dashboard Berita Teknologi Pertahanan",
    description=(
        "API dashboard OSINT berita teknologi pertahanan. Login wajib untuk "
        "seluruh endpoint kecuali /api/auth/login dan /health; endpoint "
        "/api/admin dan /api/akun mensyaratkan peran tertentu. Seluruh "
        "ringkasan dihasilkan AI dan harus diperlakukan sebagai bantuan "
        "telaah, bukan pengganti sumber aslinya."
    ),
    version="0.1.0",
)

# Frontend berjalan di origin berbeda saat pengembangan (Next.js :3000,
# API :8000), jadi tanpa CORS browser memblokir seluruh permintaan. Daftar
# origin dibuat eksplisit, bukan "*", karena nanti akan ada endpoint admin
# yang membawa kredensial — dan "*" tidak boleh dipakai bersama kredensial.
ORIGIN_DIIZINKAN = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGIN_DIIZINKAN,
    allow_credentials=True,
    # PATCH & DELETE ikut dibuka karena panel admin menyunting dan menghapus
    # berita input manual. Tanpa keduanya, browser memblokir permintaan pada
    # tahap preflight dan yang terlihat di frontend hanya "gagal terhubung" —
    # pesan yang menyesatkan, karena backendnya sendiri sebenarnya sehat.
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(berita.router)
app.include_router(mingguan.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(akun.router)


@app.get("/health", tags=["sistem"])
def health() -> dict[str, str]:
    """Cek hidup sederhana untuk verifikasi deploy."""
    return {"status": "ok"}
