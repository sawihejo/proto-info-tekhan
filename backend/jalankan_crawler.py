"""CLI crawler.

    python jalankan_crawler.py ingest              # RSS -> filter -> DB
    python jalankan_crawler.py ai                  # antrean -> AI -> DB
    python jalankan_crawler.py status              # ringkasan isi DB
    python jalankan_crawler.py uji-filter          # regresi kata kunci negara
    python jalankan_crawler.py sinkron-negara      # lengkapi relasi negara
    python jalankan_crawler.py gdelt               # sapu kandidat dari GDELT
    python jalankan_crawler.py kandidat            # lihat kandidat tersimpan
    python jalankan_crawler.py jadwal              # penjadwal harian

Fase `ingest` dan `ai` sengaja terpisah, bukan sekali jalan — lihat penjelasan
di crawler/pipeline_harian.py.
"""

from __future__ import annotations

import argparse
from datetime import date

from sqlalchemy import func, select

from app.database import SessionLocal, buat_semua_tabel
from app.models import Berita, KandidatBerita, Klasifikasi, LogCrawl, Sumber
from crawler.pipeline_harian import ingest, proses_ai, sinkron_relasi_negara


def perintah_status(db) -> None:
    total = db.scalar(select(func.count()).select_from(Berita)) or 0
    print(f"Total berita tersimpan : {total}")

    print("\nStatus pemrosesan AI:")
    for status, jumlah in db.execute(
        select(Berita.status_ai, func.count()).group_by(Berita.status_ai)
    ):
        print(f"  {status:<10} {jumlah}")

    print("\nPer sumber:")
    for media, jumlah in db.execute(
        select(Sumber.nama_media, func.count(Berita.id))
        .outerjoin(Berita, Berita.sumber_id == Sumber.id)
        .group_by(Sumber.nama_media)
        .order_by(func.count(Berita.id).desc())
    ):
        print(f"  {media:<20} {jumlah}")

    baris = db.execute(
        select(Klasifikasi.matra, func.count()).group_by(Klasifikasi.matra)
    ).all()
    if baris:
        print("\nKlasifikasi matra:")
        for matra, jumlah in baris:
            print(f"  {matra:<14} {jumlah}")

    kandidat = db.scalar(select(func.count()).select_from(KandidatBerita)) or 0
    if kandidat:
        print(f"\nKandidat GDELT: {kandidat}")
        for status, jumlah in db.execute(
            select(KandidatBerita.status, func.count()).group_by(KandidatBerita.status)
        ):
            print(f"  {status:<14} {jumlah}")

    log = db.execute(
        select(LogCrawl).order_by(LogCrawl.dimulai.desc()).limit(5)
    ).scalars().all()
    if log:
        print("\nLima eksekusi terjadwal terakhir:")
        for x in log:
            tanda = "ok" if x.berhasil else "GAGAL"
            print(f"  {x.dimulai:%Y-%m-%d %H:%M} {x.nama_job:<12} {tanda}")


def perintah_kandidat(db, arg) -> None:
    stmt = select(KandidatBerita).order_by(KandidatBerita.tanggal_terbit.desc())
    if arg.negara:
        stmt = stmt.where(KandidatBerita.kode_negara_diminta.in_(arg.negara))
    if arg.status:
        stmt = stmt.where(KandidatBerita.status == arg.status)
    baris = db.scalars(stmt.limit(arg.limit)).all()

    print(f"{len(baris)} kandidat:\n")
    for k in baris:
        konfirmasi = k.kode_negara_terkonfirmasi or "—"
        print(f"  #{k.id} [{k.tanggal_terbit}] {k.kode_negara_diminta}"
              f" (judul cocok: {konfirmasi}) {k.status}")
        print(f"     {k.judul[:88]}")
        print(f"     {k.domain} · kueri: {k.kueri}")
        print(f"     {k.url[:100]}")
        print()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="perintah")

    sub.add_parser("ingest", help="RSS -> filter negara -> DB")
    sub.add_parser("ai", help="antrean -> pipeline AI -> DB")
    sub.add_parser("status", help="ringkasan isi database")
    sub.add_parser("uji-filter", help="regresi kata kunci negara")
    sub.add_parser("jadwal", help="jalankan penjadwal harian")

    s = sub.add_parser("sinkron-negara", help="lengkapi relasi negara berita lama")
    s.add_argument("--terapkan", action="store_true",
                   help="tulis perubahan (tanpa ini hanya uji coba)")

    g = sub.add_parser("gdelt", help="sapu kandidat berita dari GDELT")
    g.add_argument("--sejak", default="2025-01-01")
    g.add_argument("--sampai", default=None)
    g.add_argument("--negara", nargs="*", default=None,
                   help="kode ISO-3, mis. --negara AUS IND")
    g.add_argument("--batas", type=int, default=60,
                   help="maksimum permintaan API dalam satu sapuan")

    k = sub.add_parser("kandidat", help="lihat kandidat tersimpan")
    k.add_argument("--negara", nargs="*", default=None)
    k.add_argument("--status", default=None)
    k.add_argument("--limit", type=int, default=25)

    arg = p.parse_args()
    if arg.perintah is None:
        arg.perintah = "status"

    if arg.perintah == "jadwal":
        # Diimpor lazy: apscheduler tidak perlu terpasang untuk perintah lain.
        from crawler.scheduler import jalankan

        buat_semua_tabel()
        jalankan()
        return 0

    buat_semua_tabel()
    with SessionLocal() as db:
        if arg.perintah == "ingest":
            stat = ingest(db)
            print("\n--- ringkasan ingest ---")
            for kunci, nilai in stat.items():
                print(f"  {kunci:<14} {nilai}")

        elif arg.perintah == "ai":
            stat = proses_ai(db)
            print("\n--- ringkasan pemrosesan AI ---")
            for kunci, nilai in stat.items():
                print(f"  {kunci:<10} {nilai}")

        elif arg.perintah == "status":
            perintah_status(db)

        elif arg.perintah == "uji-filter":
            from crawler.uji_filter import jalankan as uji

            return uji(db)

        elif arg.perintah == "sinkron-negara":
            stat = sinkron_relasi_negara(db, terapkan=arg.terapkan)
            print(f"\n  {stat}")

        elif arg.perintah == "gdelt":
            from crawler.sapu_gdelt import sapu

            stat = sapu(
                db,
                kode_negara=arg.negara,
                sejak=date.fromisoformat(arg.sejak),
                sampai=date.fromisoformat(arg.sampai) if arg.sampai else None,
                batas_permintaan=arg.batas,
            )
            print("\n--- ringkasan sapuan GDELT ---")
            for kunci, nilai in stat.items():
                print(f"  {kunci:<24} {nilai}")

        elif arg.perintah == "kandidat":
            perintah_kandidat(db, arg)

        else:
            p.print_help()
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
