"""Endpoint publik untuk daftar/detail berita.

TODO (Opus), minimum untuk Iterasi 2 (belum perlu filter matra/negara/tanggal
penuh — itu Iterasi 3):
- GET /berita           -> daftar berita (join ringkasan + klasifikasi)
- GET /berita/{id}      -> detail satu berita
"""

from fastapi import APIRouter

router = APIRouter(prefix="/berita", tags=["berita"])
