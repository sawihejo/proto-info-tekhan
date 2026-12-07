"""Migrasi manual kolom `klasifikasi` untuk memisahkan matra dari kategori
tambahan (siber/lintas-matra/kebijakan-umum).

Doktrin TNI: matra hanya berarti tiga angkatan (darat/laut/udara). Sebelum
migrasi ini, kolom `matra` juga menampung "siber" dan "lintas-matra" sebagai
matra keempat/kelima — kelemahan konseptual yang diperbaiki di sini dengan
memindahkan nilai itu ke kolom baru `kategori_tambahan`.

Proyek ini tidak memakai Alembic (lihat migrasi_peran.py), dan
Base.metadata.create_all TIDAK meng-ALTER tabel yang sudah ada. Skrip ini
menambal selisihnya. Aman dijalankan berkali-kali (idempotent).

PENTING: baris yang berpindah ke kategori_tambahan="lintas-matra" di sini
SEMENTARA semuanya tetap berlabel "lintas-matra" — migrasi ini TIDAK
memutuskan mana yang genuinely lintas-matra vs sebenarnya kebijakan-umum,
itu tugas `python -m app.reklasifikasi_lintas_matra` (jalankan SESUDAH
skrip ini, sekali).

Jalankan: python -m app.migrasi_kategori_tambahan
"""

from __future__ import annotations

from sqlalchemy import text

from .database import engine


def jalankan() -> None:
    with engine.begin() as koneksi:
        koneksi.execute(
            text(
                "ALTER TABLE klasifikasi ADD COLUMN IF NOT EXISTS "
                "kategori_tambahan VARCHAR(20)"
            )
        )
        koneksi.execute(
            text(
                "ALTER TABLE klasifikasi ADD COLUMN IF NOT EXISTS "
                "kategori_tambahan_ai VARCHAR(20)"
            )
        )
        koneksi.execute(text("ALTER TABLE klasifikasi ALTER COLUMN matra DROP NOT NULL"))

        for nama_lama in ("ck_klasifikasi_matra", "ck_klasifikasi_matra_ai"):
            koneksi.execute(
                text(f"ALTER TABLE klasifikasi DROP CONSTRAINT IF EXISTS {nama_lama}")
            )

        # Urutan penting: siber dulu baru lintas-matra, supaya query kedua
        # tidak ikut memindahkan baris yang baru saja dipindah query pertama
        # (keduanya menyaring WHERE matra = <nilai>, jadi urutan sebenarnya
        # tidak saling mengganggu, tapi dipisah eksplisit untuk kejelasan
        # dan supaya jumlah baris tiap tahap bisa dilaporkan terpisah).
        for nilai in ("siber", "lintas-matra"):
            hasil = koneksi.execute(
                text(
                    """
                    UPDATE klasifikasi
                    SET kategori_tambahan = matra,
                        kategori_tambahan_ai = matra_ai,
                        matra = NULL,
                        matra_ai = NULL
                    WHERE matra = :nilai
                    """
                ),
                {"nilai": nilai},
            )
            print(f"Dipindah dari matra ke kategori_tambahan='{nilai}': {hasil.rowcount} baris")

        for nama_baru, definisi in (
            (
                "ck_klasifikasi_matra",
                "matra IS NULL OR matra IN ('darat', 'laut', 'udara')",
            ),
            (
                "ck_klasifikasi_matra_ai",
                "matra_ai IS NULL OR matra_ai IN ('darat', 'laut', 'udara')",
            ),
            (
                "ck_klasifikasi_kategori_tambahan",
                "kategori_tambahan IS NULL OR kategori_tambahan IN "
                "('siber', 'lintas-matra', 'kebijakan-umum')",
            ),
            (
                "ck_klasifikasi_satu_klasifikasi",
                "(matra IS NOT NULL) != (kategori_tambahan IS NOT NULL)",
            ),
        ):
            koneksi.execute(
                text(
                    f"""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_constraint WHERE conname = '{nama_baru}'
                        ) THEN
                            ALTER TABLE klasifikasi
                            ADD CONSTRAINT {nama_baru}
                            CHECK ({definisi});
                        END IF;
                    END $$;
                    """
                )
            )

        koneksi.execute(
            text(
                "ALTER TABLE laporan_mingguan ADD COLUMN IF NOT EXISTS "
                "per_kategori_tambahan JSON NOT NULL DEFAULT '{}'::json"
            )
        )

        hasil_matra = koneksi.execute(
            text("SELECT matra, COUNT(*) FROM klasifikasi GROUP BY matra ORDER BY matra")
        ).all()
        hasil_kategori = koneksi.execute(
            text(
                "SELECT kategori_tambahan, COUNT(*) FROM klasifikasi "
                "GROUP BY kategori_tambahan ORDER BY kategori_tambahan"
            )
        ).all()

    print("\nMigrasi selesai. Distribusi akhir:")
    print("  matra:")
    for matra, jumlah in hasil_matra:
        print(f"    {matra}: {jumlah}")
    print("  kategori_tambahan:")
    for kategori, jumlah in hasil_kategori:
        print(f"    {kategori}: {jumlah}")


if __name__ == "__main__":
    jalankan()
