"""Migrasi manual: kolom `users.versi_token` + tabel `percobaan_login`.

Bagian dari brief keamanan sesi (29 September 2026): batas waktu sesi per
peran, pencabutan token di server, dan batas percobaan login. Lihat
app/auth.py dan brief/keamanan-sesi-dan-retensi-data.md.

Proyek ini tidak memakai Alembic (lihat catatan di app/database.py dan
app/migrasi_peran.py) — Base.metadata.create_all TIDAK meng-ALTER tabel yang
sudah ada, hanya membuat tabel yang belum ada. Kolom baru di models.py tidak
akan muncul di database yang sudah berjalan tanpa skrip ini.

Aman dijalankan berkali-kali (idempotent): tiap perintah memeriksa dulu
apakah perubahannya sudah ada sebelum menerapkannya.

Jalankan: python -m app.migrasi_sesi
"""

from __future__ import annotations

from sqlalchemy import text

from .database import engine


def jalankan() -> None:
    with engine.begin() as koneksi:
        koneksi.execute(
            text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                "versi_token INTEGER NOT NULL DEFAULT 0"
            )
        )
        koneksi.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS percobaan_login (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(50) NOT NULL,
                    dicoba_pada TIMESTAMP NOT NULL DEFAULT NOW(),
                    berhasil BOOLEAN NOT NULL DEFAULT FALSE
                )
                """
            )
        )
        koneksi.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_percobaan_login_username "
                "ON percobaan_login (username)"
            )
        )

    print("Migrasi selesai: users.versi_token dan tabel percobaan_login siap.")


if __name__ == "__main__":
    jalankan()
