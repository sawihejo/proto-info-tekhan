"""Migrasi manual kolom `users` untuk tiga peran (pengguna/pengelola/admin).

Proyek ini tidak memakai Alembic (lihat catatan di app/database.py dan
app/seed_admin.py), dan Base.metadata.create_all TIDAK meng-ALTER tabel yang
sudah ada, hanya membuat tabel yang belum ada. Kolom `aktif`, `dibuat_pada`,
dan constraint `ck_users_role` baru di models.py tidak akan muncul di
database yang sudah berjalan tanpa skrip ini.

Aman dijalankan berkali-kali (idempotent): tiap perintah memeriksa dulu
apakah perubahannya sudah ada sebelum menerapkannya.

Jalankan: python -m app.migrasi_peran
"""

from __future__ import annotations

from sqlalchemy import text

from .database import engine


def jalankan() -> None:
    with engine.begin() as koneksi:
        koneksi.execute(
            text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                "aktif BOOLEAN NOT NULL DEFAULT TRUE"
            )
        )
        koneksi.execute(
            text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                "dibuat_pada TIMESTAMP NOT NULL DEFAULT NOW()"
            )
        )
        # Constraint role: user lama sebelum migrasi ini semuanya "admin"
        # (nilai default lama), yang tetap valid di constraint baru, jadi
        # tidak perlu normalisasi data sebelum menambah constraint.
        koneksi.execute(
            text(
                """
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_constraint
                        WHERE conname = 'ck_users_role'
                    ) THEN
                        ALTER TABLE users
                        ADD CONSTRAINT ck_users_role
                        CHECK (role IN ('pengguna', 'pengelola', 'admin'));
                    END IF;
                END $$;
                """
            )
        )

        hasil = koneksi.execute(
            text("SELECT role, COUNT(*) FROM users GROUP BY role ORDER BY role")
        ).all()

    print("Migrasi selesai. Jumlah akun per peran:")
    if not hasil:
        print("  (belum ada akun sama sekali)")
    for role, jumlah in hasil:
        print(f"  {role}: {jumlah}")


if __name__ == "__main__":
    jalankan()
