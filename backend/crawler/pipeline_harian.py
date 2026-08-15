"""Orkestrator harian, DIPISAH JADI DUA FASE yang berjalan terpisah:

    Fase 1 — ingest()    : RSS -> filter negara -> dedup -> simpan DB
                           Deterministik, tanpa AI, tanpa batas kuota.
    Fase 2 — proses_ai() : ambil berita status_ai='menunggu' -> AI -> simpan
                           Terbatas kuota (20 request/hari = ~10 artikel).

Kenapa dipisah, bukan satu alur seperti rancangan awal: kuota Gemini free tier
terbukti habis di tengah batch (Iterasi 1, 11 Agustus 2026). Kalau fetch dan
AI menyatu, batch yang terpotong di tengah berarti berita yang sudah diambil
ikut hilang dan harus di-fetch ulang esok hari. Dengan dipisah, ingest tetap
menyapu bersih tiap hari, dan pemrosesan AI mengejar antrean sesuai kuota yang
tersedia.

INI SATU-SATUNYA FILE yang menyentuh modul AI/ — sama seperti _minta_json di
AI/summarizer/pipeline.py yang mengurung semua panggilan SDK di satu tempat.
"""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Berita, Klasifikasi, Negara, RingkasanBerita, Sumber

from .dedup import hash_dedup
from .fetcher_rss import EntriBerita, ambil_banyak_feed
from .filter_negara import NEGARA_PILOT, cocok_negara_pilot
from .sumber_pilot import DIVERIFIKASI_PADA, SUMBER_PILOT, sumber_siap_crawl

# Berapa artikel maksimum yang diproses AI dalam satu run. Default konservatif
# karena kuota free tier = 20 request/hari dan tiap artikel butuh 3 request
# (klasifikasi + ekstraksi + ringkasan).
BATAS_AI_PER_RUN = 6


# ---------------------------------------------------------------------------
# Penyiapan data acuan
# ---------------------------------------------------------------------------


def sinkron_sumber(db: Session) -> dict[str, int]:
    """Pastikan seluruh SUMBER_PILOT ada di tabel `sumber`. Mengembalikan
    pemetaan nama_media -> id."""
    tanggal_verifikasi = date.fromisoformat(DIVERIFIKASI_PADA)
    peta: dict[str, int] = {}

    for entri in SUMBER_PILOT:
        sumber = db.scalar(
            select(Sumber).where(Sumber.nama_media == entri["nama_media"])
        )
        if sumber is None:
            sumber = Sumber(nama_media=entri["nama_media"])
            db.add(sumber)

        sumber.negara_asal = entri["negara_asal"]
        sumber.tier_kredibilitas = entri["tier_kredibilitas"]
        sumber.url_rss = entri["url_rss"]
        sumber.robots_dicek_pada = tanggal_verifikasi
        sumber.catatan_kepatuhan = entri["catatan_kepatuhan"]
        db.flush()
        peta[entri["nama_media"]] = sumber.id

    db.commit()
    return peta


def sinkron_negara_pilot(db: Session) -> int:
    negara = db.scalar(select(Negara).where(Negara.nama == NEGARA_PILOT))
    if negara is None:
        negara = Negara(
            nama=NEGARA_PILOT,
            kode_iso="FRA",
            koordinat_lat=46.6034,
            koordinat_lng=1.8883,
        )
        db.add(negara)
        db.commit()
    return negara.id


# ---------------------------------------------------------------------------
# Fase 1 — ingest (tanpa AI)
# ---------------------------------------------------------------------------


def ingest(db: Session, verbose: bool = True) -> dict[str, int]:
    """RSS -> filter negara -> dedup -> simpan sebagai status_ai='menunggu'."""
    peta_sumber = sinkron_sumber(db)
    sinkron_negara_pilot(db)

    daftar = sumber_siap_crawl()
    if verbose:
        print(f"Mengambil {len(daftar)} feed (jeda 3 detik antar-request)...")

    per_media = ambil_banyak_feed(daftar)

    stat = {"diambil": 0, "lolos_filter": 0, "duplikat": 0, "disimpan": 0}

    for nama_media, entri_list in per_media.items():
        stat["diambil"] += len(entri_list)
        if verbose:
            print(f"\n{nama_media}: {len(entri_list)} entri")

        for entri in entri_list:
            cocok, pemicu = cocok_negara_pilot(entri.judul, entri.teks)
            if not cocok:
                continue
            stat["lolos_filter"] += 1

            kunci = hash_dedup(entri.judul, entri.tanggal_terbit)
            sudah_ada = db.scalar(select(Berita).where(Berita.hash_dedup == kunci))
            if sudah_ada is not None:
                stat["duplikat"] += 1
                if verbose:
                    print(f"  = duplikat: {entri.judul[:65]}")
                continue

            db.add(
                Berita(
                    judul=entri.judul,
                    url=entri.url,
                    tanggal_terbit=entri.tanggal_terbit,
                    tanggal_crawl=datetime.now(),
                    teks_mentah=entri.teks,
                    bahasa=entri.bahasa,
                    sumber_id=peta_sumber.get(nama_media),
                    hash_dedup=kunci,
                    asal_input="crawler",
                    status_ai="menunggu",
                    catatan_filter=f"filter negara memicu: {', '.join(pemicu)}",
                )
            )
            stat["disimpan"] += 1
            if verbose:
                print(f"  + {entri.judul[:65]}")
                print(f"      pemicu: {', '.join(pemicu)}")

    db.commit()
    return stat


# ---------------------------------------------------------------------------
# Fase 2 — pemrosesan AI (terbatas kuota)
# ---------------------------------------------------------------------------


def _muat_summarizer():
    """Import modul AI/ secara lazy.

    AI/ bukan package pip, jadi disambung lewat sys.path. Dibuat lazy supaya
    fase ingest tetap bisa jalan di mesin yang belum menyiapkan penyedia AI
    (dulu: belum punya GEMINI_API_KEY; sekarang: Ollama belum terpasang).
    """
    ai_dir = Path(__file__).resolve().parent.parent.parent / "AI"
    if str(ai_dir) not in sys.path:
        sys.path.insert(0, str(ai_dir))
    from summarizer import analisis, buat_client  # type: ignore

    return analisis, buat_client


# Penanda kegagalan yang bersifat sementara (kuota/jaringan/konfigurasi),
# bukan cacat pada data beritanya.
_PENANDA_SEMENTARA = (
    # Era Gemini: kuota habis.
    "429",
    "rate limit",
    "ratelimit",
    "resource_exhausted",
    "quota",
    "too_many_requests",
    "503",
    "unavailable",
    # Jaringan, berlaku untuk penyedia mana pun.
    "timeout",
    "timed out",
    "connection",
    "connect",
    # Era Ollama: server belum hidup atau model belum di-pull. Ini kesalahan
    # KONFIGURASI, bukan cacat data — kalau ditandai 'gagal' permanen, artikel
    # tidak akan pernah dicoba lagi walau modelnya diunduh sepuluh menit
    # kemudian. Perlakukan sebagai sementara supaya otomatis masuk antrean lagi.
    "belum diunduh",
    "model not found",
    "no such model",
)


def _kegagalan_sementara(exc: Exception) -> bool:
    jejak = f"{type(exc).__name__} {exc}".lower()
    return any(p in jejak for p in _PENANDA_SEMENTARA)


def proses_ai(db: Session, batas: int = BATAS_AI_PER_RUN, verbose: bool = True) -> dict[str, int]:
    """Proses antrean berita yang belum diringkas, sampai batas kuota."""
    analisis, buat_client = _muat_summarizer()

    antrean = list(
        db.scalars(
            select(Berita).where(Berita.status_ai == "menunggu").limit(batas)
        )
    )
    if verbose:
        total_menunggu = len(
            list(db.scalars(select(Berita).where(Berita.status_ai == "menunggu")))
        )
        print(f"Antrean: {total_menunggu} berita, memproses {len(antrean)} run ini.")

    client = buat_client()
    stat = {"berhasil": 0, "ditunda": 0, "gagal": 0}

    for berita in antrean:
        try:
            hasil = analisis(judul=berita.judul, teks=berita.teks_mentah, client=client)
        except Exception as exc:  # noqa: BLE001
            pesan = f"{type(exc).__name__}: {str(exc)[:400]}"

            # Kuota habis itu kegagalan SEMENTARA, bukan cacat pada beritanya.
            # Menandainya 'gagal' akan membuatnya tidak pernah dicoba lagi —
            # padahal besok kuota pulih. Biarkan tetap 'menunggu' supaya
            # otomatis masuk antrean run berikutnya.
            if _kegagalan_sementara(exc):
                berita.catatan_status = f"ditunda — {pesan}"
                stat["ditunda"] += 1
                label = "kuota/jaringan, ditunda"
            else:
                berita.status_ai = "gagal"
                berita.catatan_status = pesan
                stat["gagal"] += 1
                label = "gagal permanen"

            db.commit()
            if verbose:
                print(f"  ! berhenti di '{berita.judul[:45]}': {label}")
            # Hentikan batch apa pun jenis kegagalannya — melanjutkan hanya
            # akan menabrak limit yang sama berulang kali.
            break

        db.add(
            RingkasanBerita(
                berita_id=berita.id,
                what=hasil.fakta.what,
                who=hasil.fakta.who,
                when=hasil.fakta.when,
                where=hasil.fakta.where,
                why=hasil.fakta.why,
                how=hasil.fakta.how,
                ringkasan_inti=hasil.ringkasan_inti,
                dihasilkan_pada=datetime.fromisoformat(hasil.dihasilkan_pada),
                model_versi=hasil.model_versi,
            )
        )
        db.add(
            Klasifikasi(
                berita_id=berita.id,
                matra=hasil.klasifikasi_matra,
                confidence_score=hasil.confidence_score,
                relevan=hasil.relevan,
                alasan_klasifikasi=hasil.alasan_klasifikasi,
            )
        )
        berita.status_ai = "selesai"
        berita.catatan_status = None
        db.commit()

        stat["berhasil"] += 1
        if verbose:
            print(f"  + {berita.judul[:55]} -> {hasil.klasifikasi_matra} "
                  f"({hasil.confidence_score})")

    return stat
