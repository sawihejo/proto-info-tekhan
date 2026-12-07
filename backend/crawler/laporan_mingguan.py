"""Pembuat laporan mingguan (panel monitoring), dijalankan tiap Senin.

Periode dihitung dari `tanggal_terbit` (rilis di sumber), BUKAN
`tanggal_crawl`, sama seperti seluruh filter tanggal dashboard lainnya.

Beda mendasar dengan pipeline_harian.py: fungsi di sini TIDAK memanggil AI
per artikel. Ringkasan yang sudah tersimpan (`RingkasanBerita.ringkasan_inti`)
dan hitungan top alutsista dirakit lebih dulu di sini (query murni, tanpa
AI), lalu diserahkan sebagai satu paket ke
AI/summarizer/laporan_mingguan.py::buat_laporan_mingguan(), satu panggilan
AI per minggu, bukan satu per artikel.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    KATEGORI_TAMBAHAN_VALID,
    MATRA_VALID,
    Berita,
    BeritaEntitas,
    BeritaNegara,
    EntitasAlutsista,
    Klasifikasi,
    LaporanMingguan,
    Negara,
    RingkasanBerita,
    Sumber,
)

# Berapa banyak alutsista teratas disimpan per laporan. Cukup untuk panel
# ranking tanpa membuatnya jadi daftar panjang tak terbaca.
TOP_ALUTSISTA_N = 10

# Anggaran KARAKTER untuk bahan yang masuk ke SATU panggilan sintesis
# mingguan. Satuannya karakter, bukan jumlah artikel, dan itu disengaja.
#
# Versi pertama membatasi 30 artikel dan tetap gagal: 30 ringkasan pada data
# nyata berjumlah ~33.800 karakter (~9.600 token), jauh melampaui jendela
# konteks, dan Ollama membalas 500 alih-alih memotong dengan rapi. Jumlah
# artikel tidak memberi tahu apa pun tentang besar promptnya, panjang teksnya
# yang menentukan.
#
# Angkanya diturunkan dari OLLAMA_NUM_CTX_MINGGUAN (16.384 token) dikurangi
# instruksi sistem, kerangka template, dan ruang keluaran; sisanya dikonversi
# pada ~3 karakter/token yang konservatif untuk bahasa Indonesia. 22.000
# menyisakan margin lebar terhadap batas itu.
#
# Beda dari BATAS_AI_PER_RUN di pipeline_harian.py: yang itu membatasi berapa
# ARTIKEL diproses per RUN harian, yang ini membatasi berapa TEKS masuk ke
# SATU prompt. Dua perlindungan berbeda untuk masalah berbeda.
ANGGARAN_KARAKTER_SINTESIS = 22_000

# Batas atas jumlah artikel, terlepas dari anggaran karakter di atas.
# Bukan soal muat atau tidak, melainkan soal mutu: menjejalkan 60 ringkasan ke
# satu model 8B menghasilkan sintesis yang lebih buruk, bukan lebih kaya.
MAKS_ARTIKEL_SINTESIS = 25


def _muat_summarizer():
    """Import modul AI/ secara lazy, pola sama dengan pipeline_harian.py.

    Lazy supaya perintah lain (mis. lihat riwayat laporan) tidak ikut gagal
    di mesin yang belum menyiapkan Ollama.
    """
    ai_dir = Path(__file__).resolve().parent.parent.parent / "AI"
    if str(ai_dir) not in sys.path:
        sys.path.insert(0, str(ai_dir))
    from summarizer import buat_client, buat_laporan_matra, buat_rollup_mingguan  # type: ignore

    return buat_laporan_matra, buat_rollup_mingguan, buat_client


def _muat_summarizer_lampiran():
    """Sama seperti _muat_summarizer(), tapi mengimpor keempat fungsi tahap
    lampiran (Fakta/Analisis/Perbandingan/Kesimpulan). Dipisah supaya
    pemanggil yang hanya butuh laporan mingguan biasa (belum lampiran) tidak
    ikut mengimpor lebih banyak nama dari yang dipakai."""
    ai_dir = Path(__file__).resolve().parent.parent.parent / "AI"
    if str(ai_dir) not in sys.path:
        sys.path.insert(0, str(ai_dir))
    from summarizer import (  # type: ignore
        buat_client,
        buat_fakta_topik,
        buat_kelebihan_kekurangan,
        buat_kesimpulan_saran_topik,
        buat_perbandingan_benefit,
    )

    return (
        buat_fakta_topik,
        buat_kelebihan_kekurangan,
        buat_perbandingan_benefit,
        buat_kesimpulan_saran_topik,
        buat_client,
    )


# Bobot tier kredibilitas sumber, dipakai skor pemilihan topik unggulan di
# bawah. Sama urutannya dengan TIER_VALID (app/models.py): "Resmi" paling
# tinggi, "Media Umum" paling rendah -- pengumuman resmi/spesialis lebih
# layak jadi dasar topik unggulan daripada berita media umum yang belum
# tentu akurat teknis.
_BOBOT_TIER = {"Resmi": 3, "Spesialis Pertahanan": 2, "Media Umum": 1}


def pilih_topik_matra(
    db: Session,
    periode_mulai: date,
    periode_selesai: date,
    matra: str,
) -> dict | None:
    """Pilih SATU topik unggulan (alutsista/isu paling menonjol) untuk satu
    matra pada periode ini -- MURNI query + skor, TANPA AI (keputusan yang
    bisa diaudit dan direproduksi, sesuai arahan "AI pilih otomatis" tapi
    tetap harus bisa dijelaskan kenapa topik itu yang terpilih).

    Skor per entitas alutsista = jumlah berita yang menyebutnya + bobot tier
    kredibilitas sumber (dijumlah per berita) + jumlah sumber BERBEDA yang
    menyebutnya. Tiga komponen ini sengaja dijumlah, bukan salah satu saja:
    satu media umum menyebut suatu alutsista 5x kalah bermakna dibanding
    disebut 1x oleh sumber Resmi DAN 1x oleh sumber lain -- keduanya harus
    ikut terhitung.

    HANYA menghitung berita yang menyebut nama entitas di JUDULNYA, bukan
    di badan artikel mana pun -- ditemukan nyata di data produksi bahwa
    entitas "Rafale" bertaut (via BeritaEntitas, hasil ekstraksi AI yang SAH,
    bukan karangan) ke artikel yang topik utamanya sama sekali lain: berita
    Kroasia soal K239 Chunmoo yang menyinggung sekilas "Kroasia sedang
    meng-upgrade Rafale lamanya", berita Jepang-India yang menyebut India
    "juga mengoperasikan Rafale", dst. Tanpa syarat judul, artikel semacam
    itu ikut masuk jadi "Fakta" topik Rafale padahal isinya bukan tentang
    Rafale -- itulah yang mau dicegah di sini.

    Mengembalikan None kalau matra ini nol berita, ATAU tak satu pun
    berita-nya menyebut entitas alutsista bernama, ATAU tak satu pun
    entitas itu benar-benar disebut di judul berita mana pun (mis. semua
    berita kebijakan tanpa nama sistem di judulnya) -- lampiran menuliskannya
    apa adanya, bukan memaksakan topik yang tidak ada dasarnya.
    """
    berita_matra = list(
        db.scalars(_query_relevan(periode_mulai, periode_selesai, matra=matra))
    )
    if not berita_matra:
        return None

    id_ke_berita = {b.id: b for b in berita_matra}
    baris = db.execute(
        select(
            EntitasAlutsista.nama,
            BeritaEntitas.berita_id,
            Berita.judul,
            Sumber.nama_media,
            Sumber.tier_kredibilitas,
        )
        .select_from(BeritaEntitas)
        .join(EntitasAlutsista, EntitasAlutsista.id == BeritaEntitas.entitas_id)
        .join(Berita, Berita.id == BeritaEntitas.berita_id)
        .outerjoin(Sumber, Sumber.id == Berita.sumber_id)
        .where(BeritaEntitas.berita_id.in_(id_ke_berita.keys()))
    ).all()

    if not baris:
        return None

    skor: dict[str, float] = {}
    berita_per_entitas: dict[str, set[int]] = {}
    sumber_per_entitas: dict[str, set[str]] = {}
    for nama, berita_id, judul, nama_media, tier in baris:
        if nama.lower() not in judul.lower():
            continue
        skor[nama] = skor.get(nama, 0.0) + 1.0 + _BOBOT_TIER.get(tier, 1)
        berita_per_entitas.setdefault(nama, set()).add(berita_id)
        if nama_media:
            sumber_per_entitas.setdefault(nama, set()).add(nama_media)
    for nama, sumber_set in sumber_per_entitas.items():
        skor[nama] += len(sumber_set)

    if not skor:
        return None

    topik = max(skor, key=lambda k: skor[k])
    id_berita_topik = berita_per_entitas[topik]
    berita_topik = [id_ke_berita[i] for i in id_berita_topik if i in id_ke_berita]
    berita_topik.sort(key=lambda b: b.tanggal_terbit or periode_mulai, reverse=True)

    return {
        "topik": topik,
        "berita": berita_topik,
        "jumlah_berita_matra": len(berita_matra),
    }


# Batas jumlah kata cocokan minimal supaya "cocok" dengan topik -- kata
# pendek (di, ke, dan, UGV) terlalu umum untuk jadi bukti relevansi, sama
# alasannya dengan `kata_pembeda` di AI/summarizer/validasi.py::entitas_mengarang().
_PANJANG_MIN_KATA_KUNCI = 4


def _kata_kunci(topik: str) -> list[str]:
    return [k for k in re.findall(r"\w+", topik.lower()) if len(k) >= _PANJANG_MIN_KATA_KUNCI]


def cari_referensi_indonesia(
    db: Session, matra: str, topik: str, n: int = 3
) -> list[dict]:
    """Cari berita TENTANG INDONESIA sendiri yang relevan dengan `topik`,
    dari database yang SUDAH kita kumpulkan -- pengganti file referensi
    manual yang tidak bisa diandalkan tim ini isi (lihat rencana amendemen
    fitur ini).

    SENGAJA TIDAK dibatasi ke satu periode minggu: liputan Indonesia sendiri
    sudah sedikit secara struktural (brief bagian 1: proyek ini menganalisis
    DARI sudut pandang Indonesia, jadi Indonesia jarang berperan 'pelaku' di
    data kita -- lihat filter_negara.py), DAN mayoritas media pertahanan
    Indonesia utama memblokir crawler ini (temuan nyata di
    sumber_pilot.py: 3 dari 4 media diuji, Antara/Tempo/Republika,
    menolak claudebot). Membatasi ke satu minggu nyaris pasti nol hasil;
    mencari lintas SELURUH riwayat data memberi peluang nyata menemukan
    sesuatu, walau cakupannya tetap terbatas oleh dua alasan di atas.

    Skor relevansi SEDERHANA (bukan pencarian semantik): jumlah kata kunci
    topik (>=4 huruf) yang muncul di judul ATAU ringkasan_inti berita.
    Kosong (bukan galat) kalau tidak ada satu pun kecocokan -- itu kondisi
    JUJUR yang harus tercermin di laporan, bukan disamarkan.

    TIDAK memfilter `Klasifikasi.matra == matra` -- ditemukan nyata pada
    data produksi bahwa artikel Indonesia yang paling relevan justru sering
    diklasifikasi sebagai kategori_tambahan ("kebijakan-umum"/roundup lintas
    alutsista), BUKAN matra spesifik, karena artikelnya membahas beberapa
    alutsista sekaligus (mis. "Daftar Alutsista Baru Indonesia" yang
    menyebut Rafale, Falcon 8X, dan A400M dalam satu artikel). Mensyaratkan
    matra sama persis akan melewatkan artikel semacam itu untuk semua matra
    kecuali satu. `argumen matra` dipertahankan di signature untuk
    kemungkinan pemakaian lain di masa depan, tapi sengaja tidak dipakai
    memfilter query -- kata kunci topik sudah cukup menjaga relevansi.
    """
    kata = _kata_kunci(topik)
    if not kata:
        return []

    baris = db.execute(
        select(Berita.judul, Berita.tanggal_terbit, RingkasanBerita.ringkasan_inti, Sumber.nama_media)
        .select_from(Berita)
        .join(BeritaNegara, BeritaNegara.berita_id == Berita.id)
        .join(Negara, Negara.id == BeritaNegara.negara_id)
        .join(Klasifikasi, Klasifikasi.berita_id == Berita.id)
        .join(RingkasanBerita, RingkasanBerita.berita_id == Berita.id)
        .outerjoin(Sumber, Sumber.id == Berita.sumber_id)
        .where(
            Negara.kode_iso == "IDN",
            Klasifikasi.relevan.is_(True),
        )
    ).all()

    dinilai = []
    for judul, tanggal, ringkasan_inti, nama_media in baris:
        gabungan = f"{judul} {ringkasan_inti}".lower()
        skor = sum(1 for k in kata if k in gabungan)
        if skor > 0:
            dinilai.append((skor, judul, tanggal, ringkasan_inti, nama_media))

    dinilai.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "judul": judul,
            "tanggal": tanggal.isoformat() if tanggal else None,
            "ringkasan_inti": ringkasan_inti,
            "media": nama_media or "sumber tidak diketahui",
        }
        for _, judul, tanggal, ringkasan_inti, nama_media in dinilai[:n]
    ]


@lru_cache(maxsize=1)
def _muat_referensi_alutsista_indonesia_opsional() -> list[dict]:
    """Baca AI/data/alutsista_indonesia.json KALAU ada isinya -- pelengkap
    OPSIONAL untuk cari_referensi_indonesia(), bukan lagi sumber wajib
    (tim tidak selalu punya akses menyusun data ini, lihat rencana
    amendemen fitur ini). Daftar kosong kalau berkas tidak ada/kosong/rusak,
    itu kondisi normal, bukan galat."""
    path = Path(__file__).resolve().parent.parent.parent / "AI" / "data" / "alutsista_indonesia.json"
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _bangun_referensi_teks(hasil_pencarian: list[dict], matra: str) -> str:
    """Gabungkan hasil cari_referensi_indonesia() (sumber utama) dengan
    AI/data/alutsista_indonesia.json (pelengkap opsional) jadi satu teks
    siap dikirim ke buat_perbandingan_benefit()."""
    baris: list[str] = []
    for r in hasil_pencarian:
        baris.append(f"- [Dari sumber terbuka {r['media']}] {r['ringkasan_inti']}")

    manual = [
        e for e in _muat_referensi_alutsista_indonesia_opsional() if e.get("matra") == matra
    ]
    for e in manual:
        baris.append(
            f"- [Catatan manual] {e.get('nama', '?')} ({e.get('jenis', '?')}), "
            f"status: {e.get('status', '?')}. {e.get('catatan', '')}".strip()
        )

    if not baris:
        return "(tidak ada data referensi alutsista Indonesia yang ditemukan untuk matra ini)"
    return "\n".join(baris)


def minggu_lalu(hari_ini: date | None = None) -> tuple[date, date]:
    """Rentang Senin-Minggu untuk minggu KALENDER SEBELUM `hari_ini`.

    Dipanggil job Senin pagi untuk merangkum minggu yang baru saja selesai,
    bukan minggu berjalan, yang datanya belum lengkap.
    """
    hari_ini = hari_ini or date.today()
    senin_ini = hari_ini - timedelta(days=hari_ini.weekday())
    senin_lalu = senin_ini - timedelta(days=7)
    minggu_lalu_akhir = senin_ini - timedelta(days=1)
    return senin_lalu, minggu_lalu_akhir


def _query_relevan(
    periode_mulai: date,
    periode_selesai: date,
    matra: str | None = None,
    kategori_tambahan: str | None = None,
):
    """Basis query berita layak masuk laporan mingguan.

    Sengaja TIDAK mensyaratkan `status_ai == 'selesai'` secara eksplisit di
    sini, join ke RingkasanBerita/Klasifikasi sudah otomatis menyaring baris
    yang belum diproses, karena baris itu belum punya pasangannya (INNER JOIN).
    Sama seperti pola `_query_tampil()` di app/routers/berita.py.

    `matra`/`kategori_tambahan`: SALING EKSKLUSIF (mengikuti constraint
    ck_klasifikasi_satu_klasifikasi), dipakai sintesis per matra ATAU per
    kategori tambahan. Kalau keduanya None (bawaan), berarti seluruh berita
    periode ini, perilaku lama.
    """
    stmt = (
        select(Berita)
        .join(Klasifikasi, Klasifikasi.berita_id == Berita.id)
        .join(RingkasanBerita, RingkasanBerita.berita_id == Berita.id)
        .where(
            Klasifikasi.relevan.is_(True),
            Berita.tanggal_terbit >= periode_mulai,
            Berita.tanggal_terbit <= periode_selesai,
        )
    )
    if matra is not None:
        stmt = stmt.where(Klasifikasi.matra == matra)
    if kategori_tambahan is not None:
        stmt = stmt.where(Klasifikasi.kategori_tambahan == kategori_tambahan)
    return stmt


def hitung_top_alutsista(
    db: Session,
    periode_mulai: date,
    periode_selesai: date,
    matra: str | None = None,
    kategori_tambahan: str | None = None,
    n: int = TOP_ALUTSISTA_N,
) -> list[tuple[str, int]]:
    """Frekuensi kemunculan alutsista dalam periode, terurut menurun.

    Pola sama dengan `per_negara` di app/routers/berita.py::statistik():
    dihitung di DB, bukan ditarik lalu dihitung di Python. `matra`/
    `kategori_tambahan` diteruskan apa adanya ke `_query_relevan()` — lihat
    docstringnya.
    """
    ids = _query_relevan(
        periode_mulai, periode_selesai, matra=matra, kategori_tambahan=kategori_tambahan
    ).with_only_columns(Berita.id)
    hasil = db.execute(
        select(EntitasAlutsista.nama, func.count(BeritaEntitas.berita_id))
        .join(BeritaEntitas, BeritaEntitas.entitas_id == EntitasAlutsista.id)
        .where(BeritaEntitas.berita_id.in_(ids))
        .group_by(EntitasAlutsista.nama)
        .order_by(func.count(BeritaEntitas.berita_id).desc())
        .limit(n)
    )
    return [(nama, jumlah) for nama, jumlah in hasil]


def _muat_sebanyak_muatnya(ringkasan: list[str]) -> list[str]:
    """Ambil ringkasan dari daftar (terbaru dulu) selama masih muat anggaran.

    Berhenti pada batas MANA PUN yang lebih dulu tercapai: anggaran karakter
    atau jumlah artikel. Yang terbuang selalu yang paling lama dalam periode,
    karena pemanggil sudah mengurutkan terbaru di depan.
    """
    terpilih: list[str] = []
    total = 0
    for teks in ringkasan:
        if len(terpilih) >= MAKS_ARTIKEL_SINTESIS:
            break
        if total + len(teks) > ANGGARAN_KARAKTER_SINTESIS and terpilih:
            break
        terpilih.append(teks)
        total += len(teks)
    return terpilih


def _proses_satu_kategori(
    db: Session,
    periode_mulai: date,
    periode_selesai: date,
    label: str,
    filter_kwargs: dict,
    client,
    galat_client: str | None,
    buat_laporan_matra,
) -> tuple[dict, tuple[str, object] | None]:
    """Bangun satu entri per_matra/per_kategori_tambahan untuk SATU label
    (matra ATAU kategori tambahan) — logikanya identik untuk keduanya,
    dipakai dua kali oleh buat_laporan() supaya tidak terduplikasi (dan
    tidak diam-diam berbeda begitu salah satu diubah).

    Mengembalikan (entri, (label, hasil) | None) — elemen kedua None kalau
    kategori ini nol berita/gagal, dipakai pemanggil membangun daftar
    `untuk_rollup` tanpa cabang if terpisah di pemanggil.
    """
    berita_kategori = list(
        db.scalars(_query_relevan(periode_mulai, periode_selesai, **filter_kwargs))
    )
    top_kategori = hitung_top_alutsista(
        db, periode_mulai, periode_selesai, n=TOP_ALUTSISTA_N, **filter_kwargs
    )
    entri = {
        "jumlah_berita": len(berita_kategori),
        "top_alutsista": [{"nama": n, "jumlah": j} for n, j in top_kategori],
        "ringkasan_ai": None,
        "saran_ai": None,
        "status": "selesai",
        "catatan_status": None,
    }
    untuk_rollup: tuple[str, object] | None = None

    if not berita_kategori:
        entri["catatan_status"] = "tidak ada berita relevan pada kategori ini pekan ini"
    elif galat_client:
        entri["status"] = "gagal"
        entri["catatan_status"] = f"modul sintesis AI tidak termuat: {galat_client}"
    else:
        # Terbaru dulu, sama seperti pola lama: kalau _muat_sebanyak_muatnya()
        # memangkas, yang terbuang berita paling lama DALAM KATEGORI INI,
        # bukan yang paling baru.
        berita_terurut = sorted(
            berita_kategori,
            key=lambda b: b.tanggal_terbit or periode_mulai,
            reverse=True,
        )
        semua_ringkasan = [
            b.ringkasan.ringkasan_inti for b in berita_terurut if b.ringkasan is not None
        ]
        ringkasan_list = _muat_sebanyak_muatnya(semua_ringkasan)
        dipangkas = len(ringkasan_list) < len(semua_ringkasan)

        if not ringkasan_list:
            entri["catatan_status"] = (
                "tidak ada ringkasan tersimpan untuk kategori ini pekan ini"
            )
        else:
            try:
                hasil = buat_laporan_matra(
                    label=label,
                    ringkasan_list=ringkasan_list,
                    top_alutsista=top_kategori,
                    periode_mulai=periode_mulai,
                    periode_selesai=periode_selesai,
                    client=client,
                )
                entri["ringkasan_ai"] = hasil.ringkasan
                entri["saran_ai"] = hasil.saran
                if dipangkas:
                    entri["catatan_status"] = (
                        f"sintesis memakai {len(ringkasan_list)} berita "
                        f"terbaru dari {len(semua_ringkasan)} berita kategori "
                        "ini pekan ini"
                    )
                untuk_rollup = (label, hasil)
            except Exception as exc:  # noqa: BLE001
                entri["status"] = "gagal"
                entri["catatan_status"] = f"{type(exc).__name__}: {str(exc)[:400]}"

    return entri, untuk_rollup


def buat_laporan(db: Session, periode_mulai: date, periode_selesai: date) -> LaporanMingguan:
    """Rakit dan simpan satu laporan mingguan. Idempotent per periode_mulai.

    DUA TAHAP: sintesis PER KATEGORI dulu (sampai 6x — TIGA matra
    darat/laut/udara PLUS tiga kategori tambahan non-matra siber/
    lintas-matra/kebijakan-umum, satu per kategori yang punya berita minggu
    ini), lalu ROLL-UP simpulan keseluruhan dari ringkasan-ringkasan itu
    (1x). Lihat AI/summarizer/laporan_mingguan.py untuk alasan
    pemisahannya (cakupan sampel timpang pada pendekatan lama, satu
    panggilan dari sampel mentah).

    Kegagalan AI TIDAK melempar exception ke pemanggil. Kegagalan pada satu
    kategori tidak menggagalkan kategori lain maupun roll-up (roll-up
    mensintesis dari kategori yang berhasil saja); kegagalan tercatat
    berlapis, sama seperti pola `Berita.status_ai`: per kategori di
    `per_matra[matra]["status"]`/`per_kategori_tambahan[kategori]["status"]`,
    dan keseluruhan di `status` baris ini, supaya job terjadwal punya jejak
    di `log_crawl` tanpa mati tanpa penjelasan di titik mana pun.
    """
    berita_periode = list(db.scalars(_query_relevan(periode_mulai, periode_selesai)))
    top_alutsista = hitung_top_alutsista(db, periode_mulai, periode_selesai)

    per_matra: dict = {}
    per_kategori_tambahan: dict = {}
    untuk_rollup: list[tuple[str, object]] = []
    model_versi: str | None = None
    ringkasan_ai: str | None = None
    saran_ai: list | None = None
    status = "selesai"
    catatan_status: str | None = None

    if not berita_periode:
        catatan_status = "tidak ada berita relevan pada periode ini"
    else:
        client = None
        galat_client: str | None = None
        buat_laporan_matra = buat_rollup_mingguan = None
        try:
            buat_laporan_matra, buat_rollup_mingguan, buat_client = _muat_summarizer()
            client = buat_client()
            model_versi = client.nama
        except Exception as exc:  # noqa: BLE001
            galat_client = f"{type(exc).__name__}: {str(exc)[:400]}"

        # TAHAP 1 — per matra, LALU per kategori tambahan. Selalu menulis
        # SEMUA nilai ke per_matra/per_kategori_tambahan, termasuk yang nol
        # berita: kejujuran data mengalahkan kesan lengkap (PRODUCT.md),
        # kategori kosong tidak disembunyikan dari panel.
        for matra in MATRA_VALID:
            entri, hasil_rollup = _proses_satu_kategori(
                db, periode_mulai, periode_selesai, matra, {"matra": matra},
                client, galat_client, buat_laporan_matra,
            )
            per_matra[matra] = entri
            if hasil_rollup is not None:
                untuk_rollup.append(hasil_rollup)

        for kategori in KATEGORI_TAMBAHAN_VALID:
            entri, hasil_rollup = _proses_satu_kategori(
                db, periode_mulai, periode_selesai, kategori,
                {"kategori_tambahan": kategori}, client, galat_client, buat_laporan_matra,
            )
            per_kategori_tambahan[kategori] = entri
            if hasil_rollup is not None:
                untuk_rollup.append(hasil_rollup)

        kategori_berisi = sum(
            1 for m in MATRA_VALID if per_matra[m]["jumlah_berita"] > 0
        ) + sum(
            1
            for k in KATEGORI_TAMBAHAN_VALID
            if per_kategori_tambahan[k]["jumlah_berita"] > 0
        )

        # TAHAP 2 — roll-up keseluruhan dari ringkasan kategori yang berhasil.
        if galat_client:
            status = "gagal"
            catatan_status = f"modul sintesis AI tidak termuat: {galat_client}"
        elif untuk_rollup:
            try:
                hasil = buat_rollup_mingguan(
                    hasil_matra=untuk_rollup,
                    top_alutsista=top_alutsista,
                    jumlah_berita=len(berita_periode),
                    periode_mulai=periode_mulai,
                    periode_selesai=periode_selesai,
                    client=client,
                )
                ringkasan_ai = hasil.ringkasan
                saran_ai = hasil.saran
                if len(untuk_rollup) < kategori_berisi:
                    catatan_status = (
                        f"roll-up mensintesis dari {len(untuk_rollup)} dari "
                        f"{kategori_berisi} kategori yang punya berita pekan ini "
                        "(sisanya gagal disintesis di tahap per kategori)"
                    )
            except Exception as exc:  # noqa: BLE001
                status = "gagal"
                catatan_status = f"{type(exc).__name__}: {str(exc)[:400]}"
        elif kategori_berisi > 0:
            status = "gagal"
            catatan_status = "seluruh sintesis per kategori gagal, roll-up tidak dijalankan"
        else:
            catatan_status = "tidak ada berita relevan pada periode ini"

    # Upsert lewat MUTASI objek yang sudah ada, bukan delete-lalu-insert.
    # delete()+add() sempat gagal nyata di sini: DELETE ORM by-PK melapor 0
    # baris terhapus (SAWarning confirm_deleted_rows) padahal barisnya ada,
    # lalu INSERT berikutnya menabrak UniqueViolation pada periode_mulai yang
    # sama. Mutasi in-place tidak punya jendela delete/insert terpisah sama
    # sekali, jadi kelas bug itu tidak mungkin terjadi lagi.
    laporan = db.scalar(
        select(LaporanMingguan).where(LaporanMingguan.periode_mulai == periode_mulai)
    )
    if laporan is None:
        laporan = LaporanMingguan(periode_mulai=periode_mulai)
        db.add(laporan)

    laporan.periode_selesai = periode_selesai
    laporan.jumlah_berita = len(berita_periode)
    laporan.top_alutsista = [{"nama": nama, "jumlah": jumlah} for nama, jumlah in top_alutsista]
    laporan.per_matra = per_matra
    laporan.per_kategori_tambahan = per_kategori_tambahan
    laporan.ringkasan_ai = ringkasan_ai
    laporan.saran_ai = saran_ai
    laporan.model_versi = model_versi
    laporan.status = status
    laporan.catatan_status = catatan_status
    laporan.dibuat_pada = datetime.now()

    db.commit()
    db.refresh(laporan)

    # Lampiran (Nota Dinas) disusun SETELAH laporan mingguan biasa berhasil
    # tersimpan, dan kegagalannya TIDAK menggagalkan laporan mingguan itu
    # sendiri (yang sudah dipakai panel monitoring) -- dicatat di
    # laporan.lampiran["status"], sama seperti pola status/catatan_status di
    # atas untuk laporan itu sendiri.
    try:
        laporan.lampiran = susun_lampiran(db, periode_mulai, periode_selesai)
    except Exception as exc:  # noqa: BLE001
        laporan.lampiran = {
            "status": "gagal",
            "catatan_status": f"{type(exc).__name__}: {str(exc)[:400]}",
            "dibuat_pada": datetime.now().isoformat(timespec="seconds"),
            "model_versi": None,
            "per_matra": {},
        }
    db.commit()
    db.refresh(laporan)
    return laporan


def _entri_lampiran_kosong(catatan: str) -> dict:
    return {
        "topik": None,
        "jumlah_berita": 0,
        "fakta": [],
        "kelebihan": [],
        "kekurangan": [],
        "perbandingan": [],
        "benefit": [],
        "kesimpulan": None,
        "saran": None,
        "status": "selesai",
        "catatan_status": catatan,
    }


def susun_lampiran(
    db: Session, periode_mulai: date, periode_selesai: date
) -> dict:
    """Susun lampiran format Nota Dinas untuk satu periode: satu topik
    unggulan per matra (darat/laut/udara), masing-masing diisi Fakta,
    Kelebihan/Kekurangan, Perbandingan+Benefit, lalu Kesimpulan+Saran.

    Dipanggil dari buat_laporan() (sesudah laporan mingguan biasa berhasil),
    dan juga bisa dipanggil berdiri sendiri lewat
    `python jalankan_crawler.py lampiran` atau endpoint "susun ulang" tanpa
    membuat ulang laporan mingguan biasa.
    """
    (
        buat_fakta_topik,
        buat_kelebihan_kekurangan,
        buat_perbandingan_benefit,
        buat_kesimpulan_saran_topik,
        buat_client,
    ) = _muat_summarizer_lampiran()

    client = buat_client()
    per_matra: dict = {}
    status_keseluruhan = "selesai"
    ada_gagal = False
    ada_isi = False

    for matra in MATRA_VALID:
        topik_info = pilih_topik_matra(db, periode_mulai, periode_selesai, matra)
        if topik_info is None:
            per_matra[matra] = _entri_lampiran_kosong(
                "tidak terdapat perkembangan menonjol pada periode ini "
                "(nol berita relevan, atau tak satu pun menyebut alutsista bernama)"
            )
            continue

        topik = topik_info["topik"]
        berita_topik = topik_info["berita"]
        ringkasan_bersumber = [
            (b.sumber.nama_media if b.sumber else "sumber tidak diketahui", b.ringkasan.ringkasan_inti)
            for b in berita_topik
            if b.ringkasan is not None
        ]

        entri = _entri_lampiran_kosong(None)
        entri["topik"] = topik
        entri["jumlah_berita"] = len(berita_topik)
        ada_isi = True

        try:
            hasil_fakta = buat_fakta_topik(matra, topik, ringkasan_bersumber, client=client)
            entri["fakta"] = hasil_fakta.fakta

            hasil_analisis = buat_kelebihan_kekurangan(
                matra, topik, entri["fakta"], client=client
            )
            entri["kelebihan"] = hasil_analisis.kelebihan
            entri["kekurangan"] = hasil_analisis.kekurangan

            referensi_teks = _bangun_referensi_teks(
                cari_referensi_indonesia(db, matra, topik), matra
            )
            hasil_banding = buat_perbandingan_benefit(
                matra, topik, entri["fakta"], referensi_teks, client=client
            )
            entri["perbandingan"] = hasil_banding.perbandingan
            entri["benefit"] = hasil_banding.benefit

            hasil_akhir = buat_kesimpulan_saran_topik(
                matra,
                topik,
                entri["fakta"],
                entri["kelebihan"],
                entri["kekurangan"],
                client=client,
            )
            entri["kesimpulan"] = hasil_akhir.kesimpulan
            entri["saran"] = hasil_akhir.saran
        except Exception as exc:  # noqa: BLE001
            entri["status"] = "gagal"
            entri["catatan_status"] = f"{type(exc).__name__}: {str(exc)[:400]}"
            ada_gagal = True

        per_matra[matra] = entri

    if ada_gagal:
        status_keseluruhan = "sebagian" if ada_isi else "gagal"
    catatan_status = None
    if not ada_isi:
        catatan_status = "tidak ada topik unggulan yang bisa disusun periode ini"
    elif ada_gagal:
        catatan_status = "sebagian matra gagal disusun, lihat catatan per matra"

    return {
        "status": status_keseluruhan,
        "catatan_status": catatan_status,
        "dibuat_pada": datetime.now().isoformat(timespec="seconds"),
        "model_versi": client.nama,
        "per_matra": per_matra,
    }


def buat_laporan_minggu_lalu(db: Session) -> LaporanMingguan:
    """Entry point job terjadwal, lihat backend/crawler/scheduler.py."""
    mulai, selesai = minggu_lalu()
    return buat_laporan(db, mulai, selesai)
