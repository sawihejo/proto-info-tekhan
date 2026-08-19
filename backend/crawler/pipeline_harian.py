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

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    Berita,
    BeritaEntitas,
    BeritaNegara,
    EntitasAlutsista,
    Klasifikasi,
    Negara,
    RingkasanBerita,
    Sumber,
)

from .dedup import hash_dedup
from .fetcher_rss import EntriBerita, ambil_banyak_feed
from .filter_negara import PROFIL, cocok_negara, tentukan_peran
from .sumber_pilot import DIVERIFIKASI_PADA, SUMBER_PILOT, sumber_siap_crawl

# Berapa artikel maksimum yang diproses AI dalam satu run.
#
# Angka ini dulu dibatasi kuota Gemini (20 request/hari, tiap artikel butuh 3).
# Sejak pindah ke Ollama tidak ada kuota lagi — yang membatasi sekarang WAKTU:
# ~63 detik/artikel pada mesin pengembangan. 20 artikel ≈ 21 menit, masih wajar
# untuk sekali jalan per hari.
BATAS_AI_PER_RUN = 20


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


def sinkron_negara(db: Session) -> dict[str, int]:
    """Pastikan semua negara di PROFIL ada di tabel `negara`.

    Mengembalikan pemetaan kode_iso -> id. Sumber kebenarannya PROFIL di
    filter_negara.py, supaya daftar negara yang dipantau dan kata kunci
    penyaringnya tidak bisa berbeda diam-diam.
    """
    peta: dict[str, int] = {}
    for profil in PROFIL:
        negara = db.scalar(select(Negara).where(Negara.kode_iso == profil.kode_iso))
        if negara is None:
            negara = Negara(kode_iso=profil.kode_iso)
            db.add(negara)

        negara.nama = profil.nama
        negara.koordinat_lat = profil.lat
        negara.koordinat_lng = profil.lng
        negara.konteks = profil.konteks
        db.flush()
        peta[profil.kode_iso] = negara.id

    db.commit()
    return peta


# ---------------------------------------------------------------------------
# Fase 1 — ingest (tanpa AI)
# ---------------------------------------------------------------------------


def ingest(db: Session, verbose: bool = True) -> dict[str, int]:
    """RSS -> filter negara -> dedup -> simpan sebagai status_ai='menunggu'."""
    peta_sumber = sinkron_sumber(db)
    peta_negara = sinkron_negara(db)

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
            cocokan = cocok_negara(entri.judul, entri.teks)
            if not cocokan:
                continue
            stat["lolos_filter"] += 1

            kunci = hash_dedup(entri.judul, entri.tanggal_terbit)
            sudah_ada = db.scalar(select(Berita).where(Berita.hash_dedup == kunci))
            if sudah_ada is not None:
                stat["duplikat"] += 1
                if verbose:
                    print(f"  = duplikat: {entri.judul[:65]}")
                continue

            pemicu_semua = [
                f"{kode}: {', '.join(kata)}" for kode, kata in cocokan.items()
            ]
            berita = Berita(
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
                catatan_filter="filter negara memicu — " + " | ".join(pemicu_semua),
            )
            db.add(berita)
            # flush (bukan commit) supaya berita.id terisi dan bisa dipakai
            # sebagai FK di baris berita_negara, tetapi keduanya tetap masuk
            # dalam SATU transaksi — berita tanpa relasi negara akan tampil
            # sebagai titik hilang di globe, jadi keduanya harus utuh bersama.
            db.flush()

            peran = tentukan_peran(cocokan, entri.judul)
            for kode in cocokan:
                if kode in peta_negara:
                    db.add(
                        BeritaNegara(
                            berita_id=berita.id,
                            negara_id=peta_negara[kode],
                            role=peran[kode],
                        )
                    )

            stat["disimpan"] += 1
            if verbose:
                print(f"  + {entri.judul[:65]}")
                for kode, kata in cocokan.items():
                    print(f"      {kode} [{peran[kode]}]: {', '.join(kata[:5])}")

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
    # Server inferensi sesekali balas 5xx saat memuat/menukar model. Ditemukan
    # nyata: satu artikel ditandai GAGAL PERMANEN gara-gara 500 dari Ollama,
    # padahal percobaan berikutnya berhasil. Ditulis lengkap ("500 internal
    # server error"), bukan sekadar "500", supaya tidak ikut cocok dengan
    # angka 500 yang kebetulan muncul di pesan error lain.
    "500 internal server error",
    "internal server error",
    "502",
    "504",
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


def _simpan_entitas(db: Session, berita_id: int, nama_entitas: list[str]) -> None:
    """Simpan entitas alutsista hasil AI, dedup lintas berita.

    `entitas_alutsista` adalah katalog global (satu baris per alutsista), dan
    `berita_entitas` yang menghubungkannya ke berita. Jadi "Rafale" yang muncul
    di sepuluh berita tetap satu baris katalog — itu yang memungkinkan nanti
    menjawab "berita mana saja yang menyebut Rafale".

    Pencocokan pakai nama yang sudah dinormalkan (huruf kecil, spasi rapi),
    karena AI menulis nama yang sama dengan kapitalisasi berbeda antar-artikel
    ("Dassault Rafale" vs "dassault rafale"). Tanpa normalisasi, katalognya
    penuh duplikat yang tampak beda padahal sama.
    """
    for nama in nama_entitas:
        bersih = " ".join(nama.split()).strip()
        if not bersih:
            continue

        entitas = db.scalar(
            select(EntitasAlutsista).where(
                func.lower(EntitasAlutsista.nama) == bersih.lower()
            )
        )
        if entitas is None:
            entitas = EntitasAlutsista(nama=bersih)
            db.add(entitas)
            db.flush()

        sudah = db.scalar(
            select(BeritaEntitas).where(
                BeritaEntitas.berita_id == berita_id,
                BeritaEntitas.entitas_id == entitas.id,
            )
        )
        if sudah is None:
            db.add(BeritaEntitas(berita_id=berita_id, entitas_id=entitas.id))


def simpan_hasil_ai(db: Session, berita: Berita, hasil) -> None:
    """Tulis keluaran AI satu berita ke ringkasan/klasifikasi/entitas.

    Dipisah dari loop batch karena panel admin memproses SATU berita di luar
    jadwal harian, dan menyalin blok penyimpanan ini ke sana berarti dua
    tempat yang harus diubah bersamaan setiap kali skema hasil AI berubah.

    Baris lama dihapus lebih dulu supaya fungsi ini aman dipanggil ulang atas
    berita yang pernah diproses (mis. admin menjalankan ulang yang gagal);
    tanpa itu, INSERT kedua langsung menabrak primary key.
    """
    # Label yang pernah ditetapkan manusia dipertahankan menembus pemrosesan
    # ulang. Ini bukan kenyamanan, tapi syarat kebenaran data: berita input
    # admin datang bersama label acuannya, dan berita crawler bisa saja sudah
    # dikoreksi admin. Kalau keluaran AI menimpanya, koreksi manusia lenyap
    # tiap kali antrean diproses ulang — dan confusion matrix kehilangan justru
    # baris yang paling informatif, yaitu yang AI-nya salah.
    lama_klas = db.get(Klasifikasi, berita.id)
    koreksi = None
    if lama_klas is not None and lama_klas.dikoreksi_oleh is not None:
        koreksi = (
            lama_klas.matra,
            lama_klas.bentuk,
            lama_klas.dikoreksi_oleh,
            lama_klas.dikoreksi_pada,
        )

    db.execute(delete(RingkasanBerita).where(RingkasanBerita.berita_id == berita.id))
    db.execute(delete(Klasifikasi).where(Klasifikasi.berita_id == berita.id))
    db.execute(delete(BeritaEntitas).where(BeritaEntitas.berita_id == berita.id))
    db.flush()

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
    klas = Klasifikasi(
        berita_id=berita.id,
        matra=hasil.klasifikasi_matra,
        # matra_ai diisi sama dengan matra saat ini juga, bukan hanya ketika
        # admin mengoreksi — supaya pasangan (label, prediksi) selalu lengkap
        # untuk confusion matrix, termasuk pada berita yang tidak pernah
        # disentuh admin.
        matra_ai=hasil.klasifikasi_matra,
        bentuk=hasil.bentuk_kerja_sama,
        confidence_score=hasil.confidence_score,
        relevan=hasil.relevan,
        alasan_klasifikasi=hasil.alasan_klasifikasi,
    )
    if koreksi is not None:
        klas.matra, klas.bentuk, klas.dikoreksi_oleh, klas.dikoreksi_pada = koreksi
    db.add(klas)
    _simpan_entitas(db, berita.id, hasil.entitas_alutsista)


def proses_satu(db: Session, berita_id: int) -> tuple[str, str | None]:
    """Proses AI untuk satu berita. Mengembalikan (status_ai, catatan).

    Dipakai panel admin lewat BackgroundTasks. Klasifikasi sementara/permanen
    memakai _kegagalan_sementara() yang sama dengan batch harian, jadi berita
    yang gagal karena Ollama sedang memuat model tetap kembali ke antrean
    alih-alih ditandai cacat permanen.
    """
    berita = db.get(Berita, berita_id)
    if berita is None:
        return "gagal", "berita tidak ditemukan"

    analisis, buat_client = _muat_summarizer()
    try:
        hasil = analisis(
            judul=berita.judul, teks=berita.teks_mentah, client=buat_client()
        )
    except Exception as exc:  # noqa: BLE001
        pesan = f"{type(exc).__name__}: {str(exc)[:400]}"
        if _kegagalan_sementara(exc):
            berita.catatan_status = f"ditunda — {pesan}"
            # status tetap 'menunggu': batch harian akan mencobanya lagi.
        else:
            berita.status_ai = "gagal"
            berita.catatan_status = pesan
        db.commit()
        return berita.status_ai, berita.catatan_status

    simpan_hasil_ai(db, berita, hasil)
    berita.status_ai = "selesai"
    berita.catatan_status = None
    db.commit()
    return "selesai", None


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

        simpan_hasil_ai(db, berita, hasil)
        berita.status_ai = "selesai"
        berita.catatan_status = None
        db.commit()

        stat["berhasil"] += 1
        if verbose:
            print(f"  + {berita.judul[:55]} -> {hasil.klasifikasi_matra} "
                  f"({hasil.confidence_score})")

    return stat
