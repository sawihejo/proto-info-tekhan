"""Penjadwalan harian via APScheduler.

    python jalankan_crawler.py jadwal

Brief menyebut Celery+Redis untuk fase lanjut; APScheduler sudah cukup untuk
prototipe satu mesin dan tidak menuntut broker terpisah.

DUA FASE TETAP TERPISAH DI JADWAL
TODO lama di berkas ini merujuk fungsi `jalankan_pipeline_harian` yang tidak
pernah ada — dan memang tidak seharusnya ada. `ingest()` dan `proses_ai()`
dipisah karena satu batch AI yang terpotong tidak boleh ikut membuang berita
yang sudah berhasil diambil. Menyatukannya kembali di level jadwal akan
menghidupkan lagi persoalan yang sama.

JADWAL BUKAN PENEGAK BATAS LAJU
Ini yang paling mudah salah dipahami. Cron tidak menegakkan apa pun: proses
yang dijalankan ulang lima kali sehari akan meng-crawl lima kali, dan brief
bagian 4 mensyaratkan 1x per hari per sumber. Yang menegakkannya adalah
`boleh_jalan()`, yang membaca tabel `log_crawl` — bukan jadwalnya.

Jeda antar-request tetap tinggal di level fetcher (`fetcher_rss` 3 detik,
`fetcher_gdelt` 6 detik), sesuai TODO aslinya. Penjadwal sengaja tidak
menyimpan salinan angka itu: dua sumber kebenaran akan berbeda diam-diam.
"""

from __future__ import annotations

import traceback
from datetime import datetime, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import LogCrawl

from .pipeline_harian import ingest, proses_ai

# Jam lokal. Ingest lebih dulu supaya antrean sudah terisi saat pemrosesan AI
# mulai; jaraknya satu jam, cukup longgar untuk pengambilan halaman artikel.
JADWAL: dict[str, tuple[int, int]] = {
    "ingest_rss": (6, 0),
    "proses_ai": (7, 0),
    "sapu_gdelt": (5, 0),  # mingguan, lihat buat_scheduler()
    "laporan_mingguan": (8, 0),  # mingguan, setelah proses_ai — lihat buat_scheduler()
    "retensi": (3, 0),  # mingguan, jam sepi — lihat buat_scheduler()
}

# Ambang "sudah pernah jalan hari ini".
#
# 20 jam, bukan 24: job terjadwal 06:00 tidak boleh terhalang hanya karena
# eksekusi kemarin kebetulan mulai 06:05. Tetap jauh di atas setengah hari,
# jadi tidak mungkin ada dua crawl dalam satu hari.
MINIMAL_JAM_ANTAR_RUN = 20.0


def boleh_jalan(db: Session, nama_job: str) -> tuple[bool, str]:
    """Apakah job ini boleh dijalankan sekarang? Mengembalikan (boleh, alasan)."""
    terakhir = db.scalar(
        select(LogCrawl)
        .where(LogCrawl.nama_job == nama_job)
        .order_by(LogCrawl.dimulai.desc())
        .limit(1)
    )
    if terakhir is None:
        return True, "belum pernah dijalankan"

    selisih = (datetime.now() - terakhir.dimulai).total_seconds() / 3600
    if selisih < MINIMAL_JAM_ANTAR_RUN:
        return False, (
            f"sudah berjalan {selisih:.1f} jam lalu "
            f"(minimal {MINIMAL_JAM_ANTAR_RUN:.0f} jam, brief bagian 4)"
        )
    return True, f"terakhir {selisih:.1f} jam lalu"


def _jalankan(nama_job: str, kerja) -> None:
    """Bungkus satu job: penjaga batas laju, pencatatan, penanganan galat.

    Session dibuat sendiri di sini, bukan dibagi antar-job: tiap eksekusi
    berjalan di thread APScheduler-nya sendiri, dan session SQLAlchemy tidak
    dirancang dipakai lintas thread. Pola yang sama dipakai admin._jalankan_ai.
    """
    with SessionLocal() as db:
        boleh, alasan = boleh_jalan(db, nama_job)
        if not boleh:
            print(f"[{datetime.now():%H:%M:%S}] {nama_job} DILEWATI — {alasan}")
            return

        log = LogCrawl(nama_job=nama_job, dimulai=datetime.now())
        db.add(log)
        db.commit()
        print(f"[{datetime.now():%H:%M:%S}] {nama_job} mulai ({alasan})")

        try:
            stat = kerja(db)
            log.berhasil = True
            log.ringkasan = str(stat)
        except Exception as exc:  # noqa: BLE001
            # Job APScheduler yang mati diam-diam adalah kegagalan tanpa jejak:
            # tidak ada respons HTTP, tidak ada yang menonton terminalnya.
            # Sebabnya ditulis ke log_crawl supaya bisa ditemukan besok pagi.
            db.rollback()
            log = db.get(LogCrawl, log.id)
            if log is not None:
                log.berhasil = False
                log.ringkasan = f"{type(exc).__name__}: {str(exc)[:400]}"
            print(f"[{datetime.now():%H:%M:%S}] {nama_job} GAGAL: {exc}")
            traceback.print_exc()
        finally:
            if log is not None:
                log.selesai = datetime.now()
                db.commit()
                print(f"[{datetime.now():%H:%M:%S}] {nama_job} selesai — {log.ringkasan}")


def job_ingest_rss() -> None:
    _jalankan("ingest_rss", lambda db: ingest(db, verbose=False))


def job_proses_ai() -> None:
    _jalankan("proses_ai", lambda db: proses_ai(db, verbose=False))


def job_sapu_gdelt() -> None:
    from .sapu_gdelt import sapu

    # Sapuan rutin hanya melihat 7 hari terakhir. Backfill rentang penuh
    # sampai Januari 2025 adalah tindakan sekali jalan lewat CLI, bukan
    # sesuatu yang diulang tiap minggu: hasilnya akan hampir seluruhnya
    # duplikat, dengan ongkos 6 detik per permintaan.
    from datetime import date

    _jalankan(
        "sapu_gdelt",
        lambda db: sapu(db, sejak=date.today() - timedelta(days=7), verbose=False),
    )


def job_laporan_mingguan() -> None:
    from .laporan_mingguan import buat_laporan_minggu_lalu

    _jalankan("laporan_mingguan", buat_laporan_minggu_lalu)


def job_retensi() -> None:
    from .retensi import jalankan as retensi

    # verbose=False: hasilnya sudah masuk ke LogCrawl.ringkasan lewat
    # _jalankan() (str(stat)), tidak perlu diulang ke stdout proses terjadwal.
    _jalankan("retensi", lambda db: retensi(db, terapkan=True, verbose=False))


def buat_scheduler() -> BlockingScheduler:
    s = BlockingScheduler(timezone="Asia/Jakarta")

    umum = dict(
        # Tanpa ini, proses_ai yang berjalan 20+ menit bisa bertumpuk dengan
        # jadwal berikutnya, dan dua proses akan menarik antrean yang sama.
        max_instances=1,
        # Laptop pengembangan tidur atau dimatikan. Tanpa coalesce, tiga hari
        # mati berarti tiga eksekusi beruntun saat dinyalakan — melanggar
        # brief bagian 4 justru lewat mekanisme pemulihannya. (boleh_jalan()
        # akan menahannya juga, tapi lebih baik tidak mengandalkan satu lapis.)
        coalesce=True,
        misfire_grace_time=3600,
        replace_existing=True,
    )

    jam, menit = JADWAL["ingest_rss"]
    s.add_job(job_ingest_rss, "cron", hour=jam, minute=menit, id="ingest_rss", **umum)

    jam, menit = JADWAL["proses_ai"]
    s.add_job(job_proses_ai, "cron", hour=jam, minute=menit, id="proses_ai", **umum)

    # GDELT MINGGUAN, bukan harian: sapuannya menanyakan rentang yang sama tiap
    # kali, jadi harian berarti puluhan permintaan per hari untuk hasil yang
    # hampir seluruhnya duplikat.
    jam, menit = JADWAL["sapu_gdelt"]
    s.add_job(
        job_sapu_gdelt,
        "cron",
        day_of_week="mon",
        hour=jam,
        minute=menit,
        id="sapu_gdelt",
        **umum,
    )

    # LAPORAN MINGGUAN, Senin setelah proses_ai (07:00) selesai — supaya
    # berita akhir pekan yang baru masuk sudah sempat diringkas AI sebelum
    # laporan mingguan menghitung top alutsista dan mensintesis simpulannya.
    jam, menit = JADWAL["laporan_mingguan"]
    s.add_job(
        job_laporan_mingguan,
        "cron",
        day_of_week="mon",
        hour=jam,
        minute=menit,
        id="laporan_mingguan",
        **umum,
    )

    # RETENSI MINGGUAN (brief keamanan sesi & retensi data, 29 September
    # 2026), Minggu dini hari — jam paling sepi dari empat job lain di
    # penjadwal ini, dan sebelum ingest_rss Senin pagi supaya keduanya tidak
    # pernah tumpang tindih memakai koneksi database yang sama.
    jam, menit = JADWAL["retensi"]
    s.add_job(
        job_retensi,
        "cron",
        day_of_week="sun",
        hour=jam,
        minute=menit,
        id="retensi",
        **umum,
    )
    return s


def jalankan() -> None:
    """Jalankan penjadwal sampai dihentikan (Ctrl+C).

    JALANKAN SEBAGAI PROSES TERPISAH, jangan dari dalam app/main.py.
    Uvicorn dengan N worker akan menjalankan penjadwal ini N kali, dan
    crawl-nya jadi N kali sehari tanpa satu pun pesan error yang menandakannya.
    """
    s = buat_scheduler()
    print("Penjadwal aktif. Ctrl+C untuk berhenti.")
    for job in s.get_jobs():
        # Sebelum s.start(), job yang baru ditambahkan berstatus "pending" dan
        # next_run_time belum di-set sama sekali (bukan None) di APScheduler
        # 3.11+ karena Job pakai __slots__ -- akses langsung melempar
        # AttributeError. getattr dengan default aman untuk kedua kasus.
        berikutnya = getattr(job, "next_run_time", None) or "dihitung saat start"
        print(f"  {job.id:12} berikutnya: {berikutnya}")
    try:
        s.start()
    except (KeyboardInterrupt, SystemExit):
        print("\nPenjadwal dihentikan.")
