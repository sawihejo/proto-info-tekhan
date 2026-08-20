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
from .fetcher_artikel import PANJANG_MIN_ARTIKEL, lengkapi_teks
from .fetcher_rss import EntriBerita, ambil_banyak_feed
from .filter_negara import PROFIL, cocok_negara, tentukan_peran
from .sumber_pilot import (
    DIVERIFIKASI_PADA,
    SUMBER_PILOT,
    butuh_ambil_halaman,
    sumber_siap_crawl,
)

# Berapa artikel maksimum yang diproses AI dalam satu run.
#
# Angka ini dulu dibatasi kuota Gemini (20 request/hari, tiap artikel butuh 3).
# Sejak pindah ke Ollama tidak ada kuota lagi — yang membatasi sekarang WAKTU:
# ~63 detik/artikel pada mesin pengembangan. 20 artikel ≈ 21 menit, masih wajar
# untuk sekali jalan per hari.
#
# Dinaikkan ke 40 pada Iterasi 4: perluasan sumber dari 2 ke 5 membuat satu
# ingest menghasilkan ~34 berita baru, jadi batas 20 berarti antrean tidak
# pernah habis dan selisihnya menumpuk tiap hari. Berita yang tidak relevan
# kini juga berhenti di tahap klasifikasi (~15 detik, bukan ~63), sehingga
# batch 40 dalam praktiknya lebih cepat daripada 20 sebelum perubahan itu.
BATAS_AI_PER_RUN = 40

# Berapa halaman artikel maksimum yang diunduh dalam satu run ingest.
#
# Rem, bukan target. Tiga sumber berkutipan menghasilkan ~45 entri per hari,
# jadi 80 memberi kelonggaran tanpa membuka kemungkinan satu perintah menembak
# situs orang ratusan kali karena feed-nya kebetulan membesar. Dengan jeda 3
# detik, 80 halaman ≈ 4 menit.
BATAS_AMBIL_ARTIKEL_PER_RUN = 80

# Berapa kegagalan SEMENTARA beruntun sebelum batch menyerah.
#
# 3 dipilih karena kegagalan Ollama yang teramati sifatnya tunggal: satu 500
# saat menukar model, lalu artikel berikutnya berhasil. Tiga berturut-turut
# berarti sesuatu yang lebih besar — server mati atau model terhapus — dan
# mencoba artikel keempat hanya menambah waktu tunggu tanpa hasil.
BATAS_GAGAL_BERUNTUN = 3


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

    # Lengkapi teks untuk sumber yang feed-nya hanya memuat kutipan.
    #
    # Dilakukan SEBELUM filter negara, bukan sesudah — dan itu keputusan yang
    # membayar mahal. Menyaring dulu berdasarkan kutipan 150 karakter akan
    # membuang hampir semua berita yang relevan, karena nama platform dan
    # negara umumnya muncul di badan artikel, bukan di paragraf pembuka.
    # Ongkosnya: mengunduh halaman yang nanti dibuang filter. Itu ongkos yang
    # memang harus dibayar untuk bisa menyaringnya dengan benar.
    sisa_kuota = BATAS_AMBIL_ARTIKEL_PER_RUN
    for nama_media, entri_list in per_media.items():
        if not butuh_ambil_halaman(nama_media) or sisa_kuota <= 0:
            continue
        potong = entri_list[:sisa_kuota]
        if verbose:
            print(f"\n{nama_media}: mengambil {len(potong)} halaman artikel...")
        stat_ambil = lengkapi_teks(potong, verbose=verbose)
        sisa_kuota -= stat_ambil["dicoba"]
        if verbose:
            print(f"      {stat_ambil}")

    stat = {
        "diambil": 0,
        "lolos_filter": 0,
        "duplikat": 0,
        "disimpan": 0,
        "teks_kurang": 0,
    }

    for nama_media, entri_list in per_media.items():
        stat["diambil"] += len(entri_list)
        if verbose:
            print(f"\n{nama_media}: {len(entri_list)} entri")

        for entri in entri_list:
            # Entri yang teksnya tetap pendek setelah upaya pengambilan
            # halaman dibuang, bukan disimpan seadanya. Baris `berita` yang
            # berisi potongan akan menghasilkan ringkasan AI yang terbaca
            # wajar tapi dikarang — kegagalan yang tidak terlihat di mana pun
            # sampai ada yang membandingkannya dengan artikel aslinya.
            if len(entri.teks) < PANJANG_MIN_ARTIKEL:
                stat["teks_kurang"] += 1
                continue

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


def sinkron_relasi_negara(
    db: Session, terapkan: bool = False, verbose: bool = True
) -> dict[str, int]:
    """Lengkapi relasi berita-negara setelah kata kunci filter diperluas.

    Relasi `berita_negara` hanya ditulis saat ingest, jadi berita yang sudah
    tersimpan tidak otomatis mendapat negara yang kata kuncinya baru ditambahkan
    — dan meng-ingest ulang cuma menghasilkan duplikat yang ditolak dedup.
    Fungsi ini menghitung ulang cocok_negara() atas teks yang SUDAH tersimpan.
    Nol panggilan AI.

    HANYA MENAMBAH, dan selalu sebagai 'terlibat'. Baris yang sudah ada —
    termasuk penunjukan 'pelaku' — tidak pernah diubah maupun dihapus.
    Alasannya: sebagian peran itu hasil koreksi admin lewat panel, dan
    menghitung ulang seluruhnya berarti membuang penilaian manusia demi
    keluaran heuristik. Kalau pelaku suatu berita memang keliru, jalurnya
    PATCH /api/admin/berita/{id}, bukan sapuan massal.

    Default dry-run: `terapkan=False` mencetak rencana tanpa menulis apa pun.
    """
    peta_negara = {
        kode: nid for kode, nid in db.execute(select(Negara.kode_iso, Negara.id))
    }
    sudah: dict[int, set[int]] = {}
    for bid, nid in db.execute(select(BeritaNegara.berita_id, BeritaNegara.negara_id)):
        sudah.setdefault(bid, set()).add(nid)

    stat = {"diperiksa": 0, "relasi_baru": 0, "berita_tersentuh": 0}
    for berita in db.scalars(select(Berita)):
        stat["diperiksa"] += 1
        cocokan = cocok_negara(berita.judul, berita.teks_mentah or "")
        tambahan = [
            kode
            for kode in cocokan
            if kode in peta_negara
            and peta_negara[kode] not in sudah.get(berita.id, set())
        ]
        if not tambahan:
            continue

        stat["berita_tersentuh"] += 1
        stat["relasi_baru"] += len(tambahan)
        if verbose:
            print(f"  {berita.judul[:58]}")
            print(f"     + {', '.join(tambahan)} (terlibat)")
        if terapkan:
            for kode in tambahan:
                db.add(
                    BeritaNegara(
                        berita_id=berita.id,
                        negara_id=peta_negara[kode],
                        role="terlibat",
                    )
                )

    if terapkan:
        db.commit()
    elif verbose:
        print("\n  (uji coba — belum ada yang ditulis; ulangi dengan --terapkan)")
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
    from summarizer import BeritaTidakRelevan, analisis, buat_client  # type: ignore

    return analisis, buat_client, BeritaTidakRelevan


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


def _simpan_ditolak(db: Session, berita: Berita, klasifikasi) -> None:
    """Simpan hasil klasifikasi berita yang ditolak filter relevansi.

    Klasifikasinya TETAP disimpan walau ringkasannya tidak pernah dibuat.
    Berita yang tidak muncul di dashboard harus bisa ditelusuri alasannya —
    tanpa baris ini, satu-satunya jejaknya adalah status 'dilewati' tanpa
    keterangan apa pun.
    """
    db.execute(delete(Klasifikasi).where(Klasifikasi.berita_id == berita.id))
    db.flush()
    db.add(
        Klasifikasi(
            berita_id=berita.id,
            matra=klasifikasi.matra,
            matra_ai=klasifikasi.matra,
            bentuk=klasifikasi.bentuk,
            confidence_score=klasifikasi.confidence_score,
            relevan=False,
            alasan_klasifikasi=klasifikasi.alasan_singkat,
        )
    )
    berita.status_ai = "dilewati"
    berita.catatan_status = f"tidak relevan — {klasifikasi.alasan_singkat[:300]}"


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

    analisis, buat_client, BeritaTidakRelevan = _muat_summarizer()
    try:
        hasil = analisis(
            judul=berita.judul,
            teks=berita.teks_mentah,
            client=buat_client(),
            lanjut_meski_tidak_relevan=False,
        )
    except BeritaTidakRelevan as exc:
        _simpan_ditolak(db, berita, exc.klasifikasi)
        db.commit()
        return "dilewati", berita.catatan_status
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
    analisis, buat_client, BeritaTidakRelevan = _muat_summarizer()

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
    stat = {"berhasil": 0, "ditunda": 0, "gagal": 0, "dilewati": 0}
    gagal_beruntun = 0

    for berita in antrean:
        try:
            hasil = analisis(
                judul=berita.judul,
                teks=berita.teks_mentah,
                client=client,
                # Berhenti di tahap klasifikasi kalau berita dinilai tidak
                # relevan. Sebelumnya pipeline diteruskan sampai ringkasan
                # untuk SEMUA berita, termasuk yang ditolak filter — sekitar
                # 29% dari batch pertama — dan hasilnya tidak pernah tampil
                # di mana pun. Docstring analisis() memang menyarankan nilai
                # False "saat pipeline dipasang ke crawler"; di sinilah itu.
                #
                # evaluasi.py sengaja TIDAK diubah: di sana ringkasan berita
                # yang ditolak justru dibutuhkan untuk menilai apakah
                # filternya yang keliru.
                lanjut_meski_tidak_relevan=False,
            )
        except BeritaTidakRelevan as exc:
            _simpan_ditolak(db, berita, exc.klasifikasi)
            db.commit()
            stat["dilewati"] += 1
            if verbose:
                print(f"  - dilewati (tidak relevan): {berita.judul[:52]}")
            continue
        except Exception as exc:  # noqa: BLE001
            pesan = f"{type(exc).__name__}: {str(exc)[:400]}"

            # Kuota habis itu kegagalan SEMENTARA, bukan cacat pada beritanya.
            # Menandainya 'gagal' akan membuatnya tidak pernah dicoba lagi —
            # padahal besok kuota pulih. Biarkan tetap 'menunggu' supaya
            # otomatis masuk antrean run berikutnya.
            if _kegagalan_sementara(exc):
                berita.catatan_status = f"ditunda — {pesan}"
                stat["ditunda"] += 1
                gagal_beruntun += 1
                label = "sementara, ditunda"
            else:
                berita.status_ai = "gagal"
                berita.catatan_status = pesan
                stat["gagal"] += 1
                gagal_beruntun = 0  # cacat data, bukan pertanda sistem sakit
                label = "gagal permanen"

            db.commit()
            if verbose:
                print(f"  ! '{berita.judul[:45]}': {label}")

            # Dulu batch berhenti pada kegagalan PERTAMA apa pun jenisnya.
            # Alasannya masuk akal untuk kuota Gemini yang habis: melanjutkan
            # memang cuma menabrak limit yang sama berulang kali.
            #
            # Sejak pindah ke Ollama, alasan itu tidak berlaku lagi. Kegagalan
            # yang muncul adalah HTTP 500 sesekali saat server menukar model —
            # sporadis, bukan menetap, dan artikel berikutnya biasanya berhasil.
            # Berhenti di situ berarti satu gangguan sesaat membatalkan 30
            # artikel sisanya, dan run harus diulang manual berkali-kali.
            #
            # Sekarang: lanjutkan, kecuali kegagalan sementara terjadi
            # BERUNTUN — itu barulah pertanda sistemik (server mati, model
            # terhapus) yang memang tidak akan membaik dengan dicoba terus.
            if gagal_beruntun >= BATAS_GAGAL_BERUNTUN:
                if verbose:
                    print(
                        f"  ! {gagal_beruntun} kegagalan sementara beruntun — "
                        f"batch dihentikan, sisanya tetap di antrean"
                    )
                break
            continue

        simpan_hasil_ai(db, berita, hasil)
        berita.status_ai = "selesai"
        berita.catatan_status = None
        db.commit()

        gagal_beruntun = 0
        stat["berhasil"] += 1
        if verbose:
            print(f"  + {berita.judul[:55]} -> {hasil.klasifikasi_matra} "
                  f"({hasil.confidence_score})")

    return stat
