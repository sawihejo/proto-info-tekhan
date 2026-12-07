"""Migrasi manual: `berita.teks_mentah` jadi nullable + kolom
`berita.teks_diarsipkan_pada`.

Bagian dari brief keamanan sesi & retensi data (29 September 2026) — arsip
bertingkat, lihat crawler/retensi.py dan
brief/keamanan-sesi-dan-retensi-data.md bagian 2.

Proyek ini tidak memakai Alembic (lihat catatan di app/database.py dan
app/migrasi_peran.py) — Base.metadata.create_all TIDAK meng-ALTER tabel yang
sudah ada. `teks_mentah` sudah NOT NULL di database yang berjalan sebelum
perubahan ini; skrip ini yang melonggarkannya.

Aman dijalankan berkali-kali (idempotent).

Jalankan: python -m app.migrasi_retensi
"""

from __future__ import annotations

from sqlalchemy import text

from .database import engine


def jalankan() -> None:
    with engine.begin() as koneksi:
        koneksi.execute(
            text("ALTER TABLE berita ALTER COLUMN teks_mentah DROP NOT NULL")
        )
        koneksi.execute(
            text(
                "ALTER TABLE berita ADD COLUMN IF NOT EXISTS "
                "teks_diarsipkan_pada TIMESTAMP NULL"
            )
        )

    print(
        "Migrasi selesai: berita.teks_mentah nullable, "
        "berita.teks_diarsipkan_pada siap."
    )


if __name__ == "__main__":
    jalankan()
