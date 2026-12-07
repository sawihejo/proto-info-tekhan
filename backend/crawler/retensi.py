"""Retensi data (brief keamanan sesi & retensi data, 29 September 2026 —
lihat brief/keamanan-sesi-dan-retensi-data.md bagian 2).

TIDAK ADA BATASAN KAPASITAS MENDESAK yang memaksa ini: dengan volume crawl
proyek ini, database masih muat nyaman bertahun-tahun (lihat perhitungan di
brief). Yang mendorong modul ini adalah tanggung jawab menyimpan teks penuh
artikel media lain selamanya, bukan kapasitas disk.

ARSIP BERTINGKAT, BUKAN HAPUS BARIS
Menghapus baris `berita` akan merusak statistik tren, peta, dan laporan
mingguan lama yang menghitung dari baris itu. Yang dilakukan di sini hanya
MENGOSONGKAN `teks_mentah` (lihat models.py::Berita) — judul, tanggal,
ringkasan, klasifikasi, negara, dan entitas TETAP UTUH, dan teks asli selalu
bisa dibuka lagi lewat `url`.

BERITA YANG DIKECUALIKAN DARI PENGARSIPAN TEKS
`Klasifikasi.dikoreksi_oleh` terisi (baris pernah disentuh manusia) TIDAK
PERNAH diarsipkan teksnya. Ini SENGAJA mencakup dua kasus sekaligus, bukan
cuma "admin mengoreksi prediksi AI yang salah":

1. Koreksi sungguhan atas prediksi AI — inilah pasangan (label manusia,
   prediksi mesin) yang jadi bahan confusion matrix (brief bagian 10).
2. Label acuan admin yang ditulis SAAT berita diinput manual (routers/
   admin.py::tambah_berita menulis `dikoreksi_oleh` sejak baris pertama
   dibuat, sebelum AI sempat jalan) — bukan koreksi dalam arti sempit, tapi
   tetap konten yang dikurasi manusia, bukan hasil crawl massal pihak
   ketiga semata.

Menggabungkan keduanya berarti SELURUH berita `admin_input` ikut terlindung
dari pengarsipan teks. Itu konsekuensi yang diterima, bukan bug: volume
input admin kecil dibanding hasil crawler, dan konten yang sudah dikurasi
manusia adalah kandidat paling lemah untuk "terlalu berisiko disimpan
selamanya" yang jadi alasan modul ini ada.

BERITA YANG BELUM PERNAH DIPROSES AI (`status_ai` 'menunggu', TANPA baris
`Klasifikasi`) TIDAK disentuh sama sekali — mengosongkan teksnya berarti
pemrosesan AI yang belum sempat jalan jadi tidak akan pernah bisa jalan.

DIJALANKAN: python jalankan_crawler.py retensi [--terapkan]
Pola `--terapkan` mengikuti konvensi yang sama dengan sinkron-negara dan
perbaiki-pelaku (pipeline_harian.py): TANPA flag ini hanya laporan uji
coba (tidak menulis apa pun), `--terapkan` benar-benar menerapkannya.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Berita, KandidatBerita, Klasifikasi, LogCrawl

# Semua ambang dalam hari, bukan bulan/tahun kalender — menghindari aritmetika
# tanggal yang berbeda-beda antar-database (lihat catatan di LogCrawl soal
# kenapa penegakan batas laju sendiri juga tidak bergantung fungsi tanggal
# spesifik dialek). 365 dipakai untuk "12 bulan", bukan 30*12=360: brief
# menyebut "12 bulan" sebagai umur setahun, bukan 360 hari.
HARI_ARSIP_RELEVAN = 365
HARI_ARSIP_TIDAK_RELEVAN = 90
HARI_HAPUS_KANDIDAT_DITOLAK = 90
HARI_HAPUS_KANDIDAT_BARU = 180
HARI_HAPUS_LOG_CRAWL = 730


def _arsipkan_teks_berita(db: Session, sekarang: date, terapkan: bool) -> int:
    """Kosongkan `teks_mentah` berita yang sudah cukup umur dan layak.

    `selectinload(Berita.klasifikasi)` memuat klasifikasi sekaligus untuk
    seluruh kandidat (bukan lazy-load per baris) — pola yang sama dipakai
    `routers/berita.py::_rakit_ringkas` untuk menghindari N+1 query.
    """
    kandidat = db.scalars(
        select(Berita)
        .where(Berita.teks_mentah.is_not(None), Berita.teks_diarsipkan_pada.is_(None))
        .options(selectinload(Berita.klasifikasi))
    ).all()

    jumlah = 0
    for b in kandidat:
        klas = b.klasifikasi
        if klas is not None and klas.dikoreksi_oleh is not None:
            continue  # pernah disunting/diinput manusia — lihat docstring modul

        acuan = b.tanggal_terbit or b.tanggal_crawl.date()
        umur_hari = (sekarang - acuan).days

        if klas is not None and klas.relevan and b.status_ai == "selesai":
            layak = umur_hari >= HARI_ARSIP_RELEVAN
        elif (klas is not None and not klas.relevan) or b.status_ai == "gagal":
            layak = umur_hari >= HARI_ARSIP_TIDAK_RELEVAN
        else:
            # Belum pernah diproses AI (status_ai 'menunggu', tanpa
            # Klasifikasi) — jangan disentuh, lihat docstring modul.
            layak = False

        if layak:
            jumlah += 1
            if terapkan:
                b.teks_mentah = None
                b.teks_diarsipkan_pada = datetime.now()

    if terapkan:
        db.commit()
    return jumlah


def _hapus_kandidat_basi(db: Session, sekarang: date, terapkan: bool) -> dict[str, int]:
    """Buang petunjuk GDELT basi — status 'dipromosikan' TIDAK disentuh
    (baris itu menunjuk ke `berita` sungguhan, jejaknya tetap perlu ada)."""
    hasil = {"kandidat_ditolak_dihapus": 0, "kandidat_baru_dihapus": 0}

    for k in db.scalars(
        select(KandidatBerita).where(
            KandidatBerita.status.in_(("ditolak", "duplikat"))
        )
    ):
        if (sekarang - k.ditemukan_pada.date()).days >= HARI_HAPUS_KANDIDAT_DITOLAK:
            hasil["kandidat_ditolak_dihapus"] += 1
            if terapkan:
                db.delete(k)

    for k in db.scalars(select(KandidatBerita).where(KandidatBerita.status == "baru")):
        if (sekarang - k.ditemukan_pada.date()).days >= HARI_HAPUS_KANDIDAT_BARU:
            hasil["kandidat_baru_dihapus"] += 1
            if terapkan:
                db.delete(k)

    if terapkan:
        db.commit()
    return hasil


def _hapus_log_lama(db: Session, sekarang: date, terapkan: bool) -> int:
    jumlah = 0
    for log in db.scalars(select(LogCrawl)):
        if (sekarang - log.dimulai.date()).days >= HARI_HAPUS_LOG_CRAWL:
            jumlah += 1
            if terapkan:
                db.delete(log)
    if terapkan:
        db.commit()
    return jumlah


def jalankan(db: Session, terapkan: bool = False, verbose: bool = True) -> dict:
    """Jalankan seluruh aturan retensi sekali. Dry-run (default): hanya
    menghitung apa yang AKAN disentuh, tidak menulis apa pun ke database.
    """
    sekarang = date.today()

    teks_diarsipkan = _arsipkan_teks_berita(db, sekarang, terapkan)
    kandidat = _hapus_kandidat_basi(db, sekarang, terapkan)
    log_dihapus = _hapus_log_lama(db, sekarang, terapkan)

    ringkasan = {
        "mode": "diterapkan" if terapkan else "uji_coba (tambahkan --terapkan untuk menulis)",
        "teks_berita_diarsipkan": teks_diarsipkan,
        **kandidat,
        "log_crawl_dihapus": log_dihapus,
    }

    if verbose:
        for kunci, nilai in ringkasan.items():
            print(f"  {kunci:<28} {nilai}")

    return ringkasan
