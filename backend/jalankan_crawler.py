"""CLI crawler Iterasi 2.

    python jalankan_crawler.py ingest     # fase 1: RSS -> DB (tanpa AI)
    python jalankan_crawler.py ai         # fase 2: antrean -> AI -> DB
    python jalankan_crawler.py status     # ringkasan isi DB

Fase sengaja dijalankan terpisah, bukan sekali jalan — lihat penjelasan di
crawler/pipeline_harian.py.
"""

from __future__ import annotations

import sys

from sqlalchemy import func, select

from app.database import SessionLocal, buat_semua_tabel
from app.models import Berita, Klasifikasi, Sumber
from crawler.pipeline_harian import ingest, proses_ai


def perintah_status(db) -> None:
    total = db.scalar(select(func.count()).select_from(Berita)) or 0
    print(f"Total berita tersimpan : {total}")

    print("\nStatus pemrosesan AI:")
    baris = db.execute(
        select(Berita.status_ai, func.count()).group_by(Berita.status_ai)
    ).all()
    for status, jumlah in baris:
        print(f"  {status:<10} {jumlah}")

    print("\nPer sumber:")
    baris = db.execute(
        select(Sumber.nama_media, func.count(Berita.id))
        .join(Berita, Berita.sumber_id == Sumber.id)
        .group_by(Sumber.nama_media)
    ).all()
    for media, jumlah in baris:
        print(f"  {media:<20} {jumlah}")

    baris = db.execute(
        select(Klasifikasi.matra, func.count()).group_by(Klasifikasi.matra)
    ).all()
    if baris:
        print("\nKlasifikasi matra:")
        for matra, jumlah in baris:
            print(f"  {matra:<14} {jumlah}")


def main() -> int:
    perintah = sys.argv[1] if len(sys.argv) > 1 else "status"
    buat_semua_tabel()

    with SessionLocal() as db:
        if perintah == "ingest":
            stat = ingest(db)
            print("\n--- ringkasan ingest ---")
            for kunci, nilai in stat.items():
                print(f"  {kunci:<14} {nilai}")
        elif perintah == "ai":
            stat = proses_ai(db)
            print("\n--- ringkasan pemrosesan AI ---")
            for kunci, nilai in stat.items():
                print(f"  {kunci:<10} {nilai}")
        elif perintah == "status":
            perintah_status(db)
        else:
            print(__doc__)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
