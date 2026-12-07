"""CLI crawler.

    python jalankan_crawler.py ingest              # RSS -> filter -> DB
    python jalankan_crawler.py ai                  # antrean -> AI -> DB
    python jalankan_crawler.py status              # ringkasan isi DB
    python jalankan_crawler.py cakupan             # validasi negara x matra
    python jalankan_crawler.py uji-filter          # regresi kata kunci negara
    python jalankan_crawler.py review-kata-kunci   # lembar review manual (--tulis/--hitung)
    python jalankan_crawler.py sinkron-negara      # lengkapi relasi negara
    python jalankan_crawler.py perbaiki-pelaku     # koreksi pelaku berita lama
    python jalankan_crawler.py gdelt               # sapu kandidat (--sumber api|csv)
    python jalankan_crawler.py kandidat            # lihat kandidat tersimpan
    python jalankan_crawler.py laporan-mingguan    # laporan mingguan (--periode)
    python jalankan_crawler.py lampiran            # susun ulang lampiran Nota Dinas (--periode)
    python jalankan_crawler.py pdf                 # render PDF Nota Dinas (--periode, --keluar)
    python jalankan_crawler.py docx                # render draf Word .docx (--periode, --keluar)
    python jalankan_crawler.py reklasifikasi-lintas-matra  # pilah "lintas-matra" lama
    python jalankan_crawler.py retensi             # arsip bertingkat (--terapkan)
    python jalankan_crawler.py jadwal              # penjadwal harian

Fase `ingest` dan `ai` sengaja terpisah, bukan sekali jalan — lihat penjelasan
di crawler/pipeline_harian.py.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from sqlalchemy import func, select

# Konsol Windows (PowerShell/cmd) default ke cp1252, sedangkan judul berita
# dari RSS asing sering memuat karakter di luar cp1252 (mis. "Türkiye" -> ğ).
# Tanpa ini, print() judul semacam itu melempar UnicodeEncodeError dan
# menghentikan seluruh proses AI di tengah antrean.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from app.database import SessionLocal, buat_semua_tabel
from app.models import (
    KATEGORI_TAMBAHAN_VALID,
    MATRA_VALID,
    Berita,
    BeritaNegara,
    KandidatBerita,
    Klasifikasi,
    LogCrawl,
    Negara,
    Sumber,
)
from crawler.pipeline_harian import (
    ingest,
    perbaiki_pelaku_negara,
    proses_ai,
    sinkron_relasi_negara,
)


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
        select(Klasifikasi.matra, func.count())
        .where(Klasifikasi.matra.is_not(None))
        .group_by(Klasifikasi.matra)
    ).all()
    if baris:
        print("\nKlasifikasi matra (darat/laut/udara):")
        for matra, jumlah in baris:
            print(f"  {matra:<14} {jumlah}")

    baris_kategori = db.execute(
        select(Klasifikasi.kategori_tambahan, func.count())
        .where(Klasifikasi.kategori_tambahan.is_not(None))
        .group_by(Klasifikasi.kategori_tambahan)
    ).all()
    if baris_kategori:
        print("\nKategori tambahan (bukan matra: siber/lintas-matra/kebijakan-umum):")
        for kategori, jumlah in baris_kategori:
            print(f"  {kategori:<14} {jumlah}")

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


def perintah_cakupan(db) -> None:
    """Validasi ulang daftar 10 negara (brief bagian 3, Siklus 6).

    Brief menulis daftar negara "perlu divalidasi ulang saat crawler mulai
    berjalan". Crawler sudah berjalan, jadi ini menjawabnya dengan angka
    nyata — bukan mengganti daftar negara, hanya melaporkan cakupannya
    sesuai keputusan pengguna pada 21 Agustus 2026.

    Dihitung atas peran 'pelaku' dan Klasifikasi.relevan == True: peran
    'terlibat' sengaja tidak dihitung di sini karena brief bagian 1
    menganalisis kerja sama DARI sudut pandang Indonesia — negara yang
    hanya disebut sebagai latar (mis. Rusia dalam artikel tentang Ukraina)
    tidak mencerminkan cakupan data yang sesungguhnya tentang negara itu.
    """
    baris = db.execute(
        select(Negara.kode_iso, Klasifikasi.matra, Klasifikasi.kategori_tambahan, func.count())
        .select_from(BeritaNegara)
        .join(Berita, Berita.id == BeritaNegara.berita_id)
        .join(Negara, Negara.id == BeritaNegara.negara_id)
        .join(Klasifikasi, Klasifikasi.berita_id == Berita.id)
        .where(BeritaNegara.role == "pelaku", Klasifikasi.relevan == True)  # noqa: E712
        .group_by(Negara.kode_iso, Klasifikasi.matra, Klasifikasi.kategori_tambahan)
    ).all()

    # matra dan kategori_tambahan saling eksklusif (tepat satu terisi per
    # baris) — digabung jadi satu dict per negara, `label` di sini adalah
    # matra ATAU kategori tambahan, mana pun yang tidak None pada baris itu.
    per_negara: dict[str, dict[str, int]] = {}
    for kode, matra, kategori, jumlah in baris:
        label = matra if matra is not None else kategori
        per_negara.setdefault(kode, {})[label] = jumlah

    semua_negara = sorted(db.scalars(select(Negara.kode_iso)))

    print("Cakupan negara x matra (peran = pelaku, relevan = True)")
    print("Matra doktrinal: darat/laut/udara. Kategori tambahan (bukan")
    print("matra, dilaporkan terpisah): siber/lintas-matra/kebijakan-umum.")
    print("=" * 60)
    for kode in semua_negara:
        ada = per_negara.get(kode, {})
        if not ada:
            print(f"  {kode}: tidak ada berita berperan pelaku sama sekali")
            continue
        rincian = ", ".join(f"{m}={ada[m]}" for m in MATRA_VALID if m in ada)
        belum = [m for m in MATRA_VALID if m not in ada]
        baris_teks = f"  {kode}: {rincian or '(tidak ada matra doktrinal)'}"
        if belum:
            baris_teks += f"  | belum ada: {', '.join(belum)}"
        else:
            baris_teks += "  | LENGKAP"
        rincian_kategori = ", ".join(
            f"{k}={ada[k]}" for k in KATEGORI_TAMBAHAN_VALID if k in ada
        )
        if rincian_kategori:
            baris_teks += f"  | kategori tambahan: {rincian_kategori}"
        print(baris_teks)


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
    sub.add_parser("cakupan", help="validasi cakupan negara x matra (peran pelaku)")
    sub.add_parser("uji-filter", help="regresi kata kunci negara")
    sub.add_parser("jadwal", help="jalankan penjadwal harian")

    s = sub.add_parser("sinkron-negara", help="lengkapi relasi negara berita lama")
    s.add_argument("--terapkan", action="store_true",
                   help="tulis perubahan (tanpa ini hanya uji coba)")

    pp = sub.add_parser(
        "perbaiki-pelaku",
        help="koreksi ulang PELAKU berita lama (pasca-perbaikan filter_negara)",
    )
    pp.add_argument("--terapkan", action="store_true",
                     help="tulis perubahan (tanpa ini hanya uji coba)")

    g = sub.add_parser("gdelt", help="sapu kandidat berita dari GDELT")
    g.add_argument("--sejak", default="2025-01-01")
    g.add_argument("--sampai", default=None)
    g.add_argument("--negara", nargs="*", default=None,
                help="kode ISO-3, mis. --negara AUS IND")
    g.add_argument("--batas", type=int, default=60,
                help="maksimum permintaan API dalam satu sapuan (jalur api)")
    g.add_argument("--sumber", choices=("api", "csv"), default="api",
                help="api = DOC API 2.0 (rentan batas laju); "
                        "csv = berkas GKG statis (tanpa batas laju)")
    g.add_argument("--berkas-per-hari", type=int, default=12,
                help="jalur csv: berkas GKG per hari, tersebar merata "
                        "(96 = seluruhnya, ~350 MB/hari)")

    k = sub.add_parser("kandidat", help="lihat kandidat tersimpan")
    k.add_argument("--negara", nargs="*", default=None)
    k.add_argument("--status", default=None)
    k.add_argument("--limit", type=int, default=25)

    lm = sub.add_parser(
        "laporan-mingguan",
        help="buat laporan mingguan (default: minggu kalender lalu)",
    )
    lm.add_argument(
        "--periode", default=None,
        help="Senin awal periode (YYYY-MM-DD); default minggu lalu",
    )

    lp = sub.add_parser(
        "lampiran",
        help="susun ulang lampiran Nota Dinas untuk laporan mingguan yang sudah ada",
    )
    lp.add_argument(
        "--periode", default=None,
        help="Senin awal periode (YYYY-MM-DD); default minggu lalu",
    )

    pdf = sub.add_parser(
        "pdf",
        help="render PDF Nota Dinas + lampiran untuk laporan mingguan yang sudah ada",
    )
    pdf.add_argument(
        "--periode", default=None,
        help="Senin awal periode (YYYY-MM-DD); default minggu lalu",
    )
    pdf.add_argument(
        "--keluar", default=None,
        help="path berkas PDF keluaran; default laporan-mingguan-<periode>.pdf",
    )

    dcx = sub.add_parser(
        "docx",
        help="render Word (.docx) draf lampiran, untuk dikoreksi manual pengelola/admin",
    )
    dcx.add_argument(
        "--periode", default=None,
        help="Senin awal periode (YYYY-MM-DD); default minggu lalu",
    )
    dcx.add_argument(
        "--keluar", default=None,
        help="path berkas .docx keluaran; default laporan-mingguan-<periode>.docx",
    )

    sub.add_parser(
        "reklasifikasi-lintas-matra",
        help="pilah baris lama kategori_tambahan='lintas-matra' (sekali, "
        "setelah migrasi taksonomi matra/kategori tambahan)",
    )

    rt = sub.add_parser(
        "retensi",
        help="arsip bertingkat: kosongkan teks berita lama, buang kandidat/log basi",
    )
    rt.add_argument("--terapkan", action="store_true",
                     help="tulis perubahan (tanpa ini hanya uji coba)")

    r = sub.add_parser(
        "review-kata-kunci",
        help="lembar review manual kata kunci 6 negara baru (Siklus 6)",
    )
    r.add_argument(
        "--tulis", default=None,
        help="tulis lembar CSV baru ke path ini (menolak menimpa yang sudah ada)",
    )
    r.add_argument(
        "--hitung", default=None,
        help="hitung presisi dari lembar CSV yang sudah diisi manusia",
    )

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

        elif arg.perintah == "cakupan":
            perintah_cakupan(db)

        elif arg.perintah == "uji-filter":
            from crawler.uji_filter import jalankan as uji

            return uji(db)

        elif arg.perintah == "sinkron-negara":
            stat = sinkron_relasi_negara(db, terapkan=arg.terapkan)
            print(f"\n  {stat}")

        elif arg.perintah == "perbaiki-pelaku":
            perubahan = perbaiki_pelaku_negara(db, terapkan=arg.terapkan)
            print(f"\n  {len(perubahan)} berita berubah pelaku-nya")

        elif arg.perintah == "gdelt":
            from crawler.sapu_gdelt import sapu

            stat = sapu(
                db,
                kode_negara=arg.negara,
                sejak=date.fromisoformat(arg.sejak),
                sampai=date.fromisoformat(arg.sampai) if arg.sampai else None,
                batas_permintaan=arg.batas,
                sumber=arg.sumber,
                berkas_per_hari=arg.berkas_per_hari,
            )
            print("\n--- ringkasan sapuan GDELT ---")
            for kunci, nilai in stat.items():
                print(f"  {kunci:<24} {nilai}")

        elif arg.perintah == "kandidat":
            perintah_kandidat(db, arg)

        elif arg.perintah == "laporan-mingguan":
            from datetime import timedelta

            from crawler.laporan_mingguan import buat_laporan, minggu_lalu

            if arg.periode:
                mulai = date.fromisoformat(arg.periode)
                selesai = mulai + timedelta(days=6)
            else:
                mulai, selesai = minggu_lalu()

            laporan = buat_laporan(db, mulai, selesai)
            print(f"\n--- laporan mingguan {mulai} s.d. {selesai} ---")
            print(f"  status         {laporan.status}")
            print(f"  jumlah_berita  {laporan.jumlah_berita}")
            print(f"  top_alutsista  {laporan.top_alutsista}")
            if laporan.catatan_status:
                print(f"  catatan        {laporan.catatan_status}")
            if laporan.ringkasan_ai:
                print(f"\n  ringkasan:\n  {laporan.ringkasan_ai}")
            if laporan.saran_ai:
                print("\n  saran:")
                for s in laporan.saran_ai:
                    print(f"    - {s}")
            if laporan.per_matra:
                print("\n  per matra:")
                for matra, entri in laporan.per_matra.items():
                    print(
                        f"    {matra:<14} {entri['jumlah_berita']:>3} berita  "
                        f"[{entri['status']}]"
                        + (f"  {entri['catatan_status']}" if entri.get("catatan_status") else "")
                    )
                    if entri.get("ringkasan_ai"):
                        print(f"      {entri['ringkasan_ai']}")
            if laporan.per_kategori_tambahan:
                print("\n  per kategori tambahan (bukan matra):")
                for kategori, entri in laporan.per_kategori_tambahan.items():
                    print(
                        f"    {kategori:<14} {entri['jumlah_berita']:>3} berita  "
                        f"[{entri['status']}]"
                        + (f"  {entri['catatan_status']}" if entri.get("catatan_status") else "")
                    )
                    if entri.get("ringkasan_ai"):
                        print(f"      {entri['ringkasan_ai']}")

        elif arg.perintah == "lampiran":
            from datetime import timedelta

            from app.models import LaporanMingguan
            from crawler.laporan_mingguan import minggu_lalu, susun_lampiran

            if arg.periode:
                mulai = date.fromisoformat(arg.periode)
                selesai = mulai + timedelta(days=6)
            else:
                mulai, selesai = minggu_lalu()

            laporan = db.scalar(
                select(LaporanMingguan).where(LaporanMingguan.periode_mulai == mulai)
            )
            if laporan is None:
                print(f"! Belum ada laporan mingguan untuk periode {mulai}. "
                      "Jalankan 'laporan-mingguan' dulu.")
                return 1

            hasil = susun_lampiran(db, mulai, selesai)
            laporan.lampiran = hasil
            db.commit()
            print(f"\n--- lampiran {mulai} s.d. {selesai} ---")
            print(f"  status    {hasil['status']}")
            if hasil.get("catatan_status"):
                print(f"  catatan   {hasil['catatan_status']}")
            for matra, entri in hasil["per_matra"].items():
                print(f"  {matra:<8} topik={entri['topik']!r} status={entri['status']}")

        elif arg.perintah == "pdf":
            from pathlib import Path as _Path

            from app.laporan_pdf import render_pdf
            from app.models import LaporanMingguan
            from crawler.laporan_mingguan import minggu_lalu

            if arg.periode:
                mulai = date.fromisoformat(arg.periode)
            else:
                mulai, _selesai = minggu_lalu()

            laporan = db.scalar(
                select(LaporanMingguan).where(LaporanMingguan.periode_mulai == mulai)
            )
            if laporan is None:
                print(f"! Belum ada laporan mingguan untuk periode {mulai}.")
                return 1

            keluar = _Path(arg.keluar) if arg.keluar else _Path(
                f"laporan-mingguan-{mulai.isoformat()}.pdf"
            )
            keluar.write_bytes(render_pdf(laporan))
            print(f"PDF ditulis ke {keluar}")

        elif arg.perintah == "docx":
            from pathlib import Path as _Path

            from app.laporan_docx import render_docx
            from app.models import LaporanMingguan
            from crawler.laporan_mingguan import minggu_lalu

            if arg.periode:
                mulai = date.fromisoformat(arg.periode)
            else:
                mulai, _selesai = minggu_lalu()

            laporan = db.scalar(
                select(LaporanMingguan).where(LaporanMingguan.periode_mulai == mulai)
            )
            if laporan is None:
                print(f"! Belum ada laporan mingguan untuk periode {mulai}.")
                return 1

            keluar = _Path(arg.keluar) if arg.keluar else _Path(
                f"laporan-mingguan-{mulai.isoformat()}.docx"
            )
            keluar.write_bytes(render_docx(laporan))
            print(f"Word (.docx) ditulis ke {keluar}")

        elif arg.perintah == "reklasifikasi-lintas-matra":
            from crawler.reklasifikasi_lintas_matra import jalankan as reklasifikasi

            ringkasan = reklasifikasi(db)
            print("\n--- ringkasan reklasifikasi lintas-matra ---")
            for kunci, nilai in ringkasan.items():
                print(f"  {kunci:<24} {nilai}")

        elif arg.perintah == "retensi":
            from crawler.retensi import jalankan as retensi

            print(f"\n--- retensi data ({'DITERAPKAN' if arg.terapkan else 'uji coba'}) ---")
            retensi(db, terapkan=arg.terapkan)

        elif arg.perintah == "review-kata-kunci":
            from pathlib import Path

            from crawler.review_kata_kunci import buat_lembar_review, hitung_presisi

            if arg.hitung:
                hitung_presisi(Path(arg.hitung))
            else:
                tujuan = Path(arg.tulis) if arg.tulis else (
                    Path("data/review") / f"kata_kunci_{date.today().isoformat()}.csv"
                )
                try:
                    buat_lembar_review(db, tujuan)
                except FileExistsError as exc:
                    print(f"! {exc}")
                    return 1

        else:
            p.print_help()
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
