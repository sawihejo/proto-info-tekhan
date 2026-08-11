"""Deduplikasi berita — hash(judul + tanggal_terbit), sesuai brief bagian 7.

Kemiripan semantik (embedding) sengaja ditunda ke fase lanjut: yang ditangani
di sini cuma kasus "berita sama persis muncul di dua feed" atau "feed yang
sama di-crawl dua kali", bukan "dua media menulis peristiwa sama dengan judul
berbeda".
"""

from __future__ import annotations

import hashlib
import re
from datetime import date


def _normalisasi_judul(judul: str) -> str:
    """Rapikan judul supaya beda spasi/tanda baca tidak dianggap berita baru."""
    judul = judul.lower().strip()
    judul = re.sub(r"\s+", " ", judul)
    judul = re.sub(r"[^\w\s]", "", judul)
    return judul


def hash_dedup(judul: str, tanggal_terbit: date | None) -> str:
    """Kunci dedup. Judul tanpa tanggal masih dianggap sah — sebagian feed
    tidak menyertakan tanggal, dan menolaknya berarti kehilangan berita."""
    bagian_tanggal = tanggal_terbit.isoformat() if tanggal_terbit else "tanpa-tanggal"
    bahan = f"{_normalisasi_judul(judul)}|{bagian_tanggal}"
    return hashlib.sha256(bahan.encode("utf-8")).hexdigest()
