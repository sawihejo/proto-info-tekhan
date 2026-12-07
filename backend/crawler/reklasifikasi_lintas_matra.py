"""Reklasifikasi satu kali baris LAMA berkategori "lintas-matra" (dijalankan
setelah `python -m app.migrasi_kategori_tambahan`, sekali saja).

LATAR BELAKANG: sebelum taksonomi dipisah, "lintas-matra" dipakai AI untuk
dua arti berbeda sekaligus (lihat AI/summarizer/prompts.py versi lama):
(a) operasi/latihan gabungan SUNGGUH melibatkan >=2 angkatan, dan (b) berita
kebijakan/anggaran/industri umum tanpa domain spesifik. Migrasi skema hanya
memindahkan kolom (siber/lintas-matra dari `matra` ke `kategori_tambahan`),
TIDAK memutuskan mana dari 240 baris "lintas-matra" itu yang genuinely
arti (a) vs (b) — itulah yang dikerjakan skrip ini, dengan memanggil AI
membaca ulang `alasan_klasifikasi` yang SUDAH TERSIMPAN (bukan teks berita
utuh), jauh lebih murah daripada klasifikasi ulang penuh.

Dijalankan lewat: python jalankan_crawler.py reklasifikasi-lintas-matra
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Berita, Klasifikasi


def _muat_summarizer():
    """Import modul AI/ secara lazy, pola sama dengan crawler/laporan_mingguan.py."""
    ai_dir = Path(__file__).resolve().parent.parent.parent / "AI"
    if str(ai_dir) not in sys.path:
        sys.path.insert(0, str(ai_dir))
    from summarizer import buat_client, reklasifikasi_lintas_matra  # type: ignore

    return reklasifikasi_lintas_matra, buat_client


def jalankan(db: Session) -> dict[str, int]:
    """Proses seluruh baris `kategori_tambahan='lintas-matra'`, kembalikan
    ringkasan {tetap_lintas_matra, pindah_kebijakan_umum, gagal}.

    Toleran kegagalan PER BARIS (pola sama seperti pipeline_harian.py):
    baris yang gagal dibiarkan "lintas-matra" apa adanya, dicatat, tidak
    menghentikan baris lain.
    """
    reklasifikasi_lintas_matra, buat_client = _muat_summarizer()
    client = buat_client()

    baris = list(
        db.execute(
            select(Klasifikasi, Berita.judul)
            .join(Berita, Berita.id == Klasifikasi.berita_id)
            .where(Klasifikasi.kategori_tambahan == "lintas-matra")
        )
    )

    ringkasan = {"tetap_lintas_matra": 0, "pindah_kebijakan_umum": 0, "gagal": 0}
    print(f"Memproses {len(baris)} baris berkategori 'lintas-matra'...")

    for i, (klas, judul) in enumerate(baris, start=1):
        try:
            hasil = reklasifikasi_lintas_matra(
                judul=judul,
                alasan_klasifikasi=klas.alasan_klasifikasi or "(tidak ada alasan tersimpan)",
                client=client,
            )
            klas.kategori_tambahan = hasil.kategori
            klas.kategori_tambahan_ai = hasil.kategori
            db.commit()
            if hasil.kategori == "lintas-matra":
                ringkasan["tetap_lintas_matra"] += 1
            else:
                ringkasan["pindah_kebijakan_umum"] += 1
            if i % 20 == 0 or i == len(baris):
                print(f"  {i}/{len(baris)} selesai...")
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            ringkasan["gagal"] += 1
            print(f"  ! gagal pada '{judul[:60]}': {type(exc).__name__}: {exc}")

    return ringkasan
