"""Migrasi manual: tambah kolom `lampiran` (Nota Dinas) ke laporan_mingguan.

Proyek ini tidak memakai Alembic (lihat migrasi_peran.py), dan
Base.metadata.create_all TIDAK meng-ALTER tabel yang sudah ada. Skrip ini
menambal selisihnya. Aman dijalankan berkali-kali (idempotent).

Kolom dibuat NULLABLE tanpa default: baris ARSIP dari sebelum fitur lampiran
ada harus tetap NULL (belum pernah disusun), bukan diisi dict kosong yang
akan terlihat seolah topiknya memang nol minggu itu.

Jalankan: python -m app.migrasi_lampiran
"""

from __future__ import annotations

from sqlalchemy import text

from .database import engine


def jalankan() -> None:
    with engine.begin() as koneksi:
        koneksi.execute(
            text(
                "ALTER TABLE laporan_mingguan ADD COLUMN IF NOT EXISTS "
                "lampiran JSON"
            )
        )

    print("Migrasi selesai: kolom laporan_mingguan.lampiran siap dipakai.")


if __name__ == "__main__":
    jalankan()
