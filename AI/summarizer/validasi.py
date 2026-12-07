"""Pemeriksaan kewarasan output model, sebelum hasilnya dipakai/disimpan.

KENAPA ADA: model kecil yang dijalankan sendiri sesekali gagal total secara
acak, bukan dengan error, melainkan dengan output yang *terlihat* sah. Pada
pengujian qwen3:4b, satu dari lima artikel menghasilkan `ringkasan_inti` yang
isinya cuma judul artikel diulang (82 karakter). Diulang tiga kali, artikel
yang sama menghasilkan ringkasan wajar, jadi ini ketidakstabilan, bukan cacat
prompt yang bisa diperbaiki sekali jadi.

Structured output menjamin BENTUKnya (skema Pydantic), tapi tidak menjamin
ISInya bermakna. Selisih itulah yang ditutup di sini.

Ini penting justru karena crawler berjalan otomatis tanpa pengawasan: tanpa
pemeriksaan ini, ringkasan cacat masuk database diam-diam dan baru ketahuan
kalau ada yang kebetulan membandingkannya dengan sumber.

Pemeriksaan di sini sengaja KASAR dan hanya menangkap kegagalan yang tak
terbantahkan. Menilai kualitas ringkasan bukan tugas kode, itu tugas rubrik
evaluasi manusia di data/eval/rubrik.md.
"""

from __future__ import annotations

import re

from .schema import (
    Fakta,
    HasilFaktaTopik,
    HasilKelebihanKekurangan,
    HasilKesimpulanSaranTopik,
    HasilLaporanMingguan,
    HasilPerbandinganBenefit,
    HasilRingkasan,
)

# Ringkasan sah pada pengujian berkisar 573-1463 karakter; kegagalan yang
# teramati 82 karakter (sepanjang judul). 200 memberi jarak aman ke keduanya.
PANJANG_MIN_RINGKASAN = 200

# Nilai yang berarti model menulis LABEL, bukan isi. Teramati nyata:
# fakta.what bernilai "factual elements" pada artikel berbahasa Inggris.
_LABEL_GENERIK = {
    "factual elements",
    "factual element",
    "peristiwa",
    "informasi",
    "fakta",
    "event",
    "n/a",
    "-",
    "",
}


# Kosakata milik INSTRUKSI, bukan milik berita pertahanan. Model kecil kadang
# menjawab dengan menguraikan tugasnya sendiri alih-alih meringkas artikel —
# teramati nyata: "Ringkasan eksekutif berita teknologi pertahanan yang
# berfokus pada aspek teknologi, menghindari struktur What/Who/When/Where/Why/
# How, mempertahankan atribusi, dan memenuhi semua aturan bahasa Indonesia."
# Panjangnya 228 karakter, jadi lolos pemeriksaan panjang; isinya nol.
# Frasa di bawah dipilih yang mustahil muncul di ringkasan berita sungguhan.
_GEMA_INSTRUKSI = (
    "ringkasan eksekutif",
    "what/who/when",
    "mempertahankan atribusi",
    "aturan bahasa",
    "sesuai instruksi",
    "teks sumber",
    "sesuai aturan",
    "yang diberikan.",
)


def _normalkan(teks: str) -> str:
    """Turunkan ke bentuk banding: huruf kecil, tanpa tanda baca & spasi ganda."""
    return re.sub(r"[^\w\s]", "", teks.lower()).strip()


# Kata benda kategori, bukan nama sistem, jadi tidak pernah sah sebagai
# entitas. Dibuang diam-diam, TIDAK memicu percobaan ulang: ini cuma derau,
# beda dari nama sistem yang dikarang (yang berbahaya dan harus diulang).
#
# Pemisahan ini perlu karena keduanya sempat tercampur: "sistem pertahanan
# udara" (terjemahan wajar dari "air defence systems" di sumber berbahasa
# Inggris) ditolak sebagai karangan hanya karena tidak berjejak harfiah,
# sehingga seluruh artikel gagal diproses tiga kali berturut-turut.
_ENTITAS_UMUM = {
    "alutsista", "amunisi", "drone", "drones", "ai", "artificial intelligence",
    "cyber operations", "cyberoperations", "cyber-operations", "operasi siber",
    "sistem pertahanan udara", "air defence systems", "air defense systems",
    "pesawat tempur", "kapal perang", "senjata", "teknologi pertahanan",
    "counter-drone technology", "teknologi penangkal drone", "rudal",
}


def bersihkan_entitas(entitas: list[str]) -> list[str]:
    """Buang kata benda kategori, sisakan yang berpotensi nama sistem."""
    return [e for e in entitas if _normalkan(e) not in _ENTITAS_UMUM]


def entitas_mengarang(entitas: list[str], teks_sumber: str) -> list[str]:
    """Entitas yang namanya tidak berjejak sama sekali di teks sumber.

    Dibutuhkan karena teramati nyata: model kecil menyalin nama alutsista dari
    CONTOH di dalam prompt, bukan dari beritanya. Artikel tentang RUU AS-Israel
    dan artikel Ukraina-Saudi sama-sama menghasilkan "Dassault Rafale",
    "Iron Dome", dan "CN-235", nama yang tidak ada di kedua berita itu.
    Contoh konkret sudah dicabut dari prompt, tetapi prompt hanya MEMINTA
    kepatuhan; pemeriksaan inilah yang membuktikannya.

    Pencocokan sengaja longgar (satu kata pembeda cukup) supaya penerjemahan
    wajar tidak ikut tertuduh: sumber menulis "Rudal Meteor", model menulis
    "Missile Meteor", kata "meteor" tetap berjejak, jadi tidak dianggap
    karangan. Yang ditangkap hanya nama yang sama sekali asing bagi sumbernya.
    """
    sumber = teks_sumber.lower()
    # Bentuk rapat (tanpa spasi/tanda hubung) menangkap nama tipe yang seluruh
    # potongannya pendek, "CN-235" jadi "cn235". Tanpa ini nama semacam itu
    # lolos: dipecah per kata, "cn" dan "235" sama-sama di bawah ambang.
    sumber_rapat = re.sub(r"\W", "", sumber)

    mengarang = []
    for e in entitas:
        if re.sub(r"\W", "", e.lower()) in sumber_rapat:
            continue
        # Kata pendek (di, of, the, GM) terlalu umum untuk jadi bukti.
        kata_pembeda = [k for k in re.findall(r"\w+", e.lower()) if len(k) >= 4]
        if kata_pembeda and any(k in sumber for k in kata_pembeda):
            continue
        mengarang.append(e)
    return mengarang


def periksa_ringkasan(
    hasil: HasilRingkasan, judul: str, teks_sumber: str = ""
) -> str | None:
    """Kembalikan alasan kegagalan, atau None bila output wajar."""
    ring = hasil.ringkasan_inti.strip()

    if not ring:
        return "ringkasan_inti kosong"

    if len(ring) < PANJANG_MIN_RINGKASAN:
        return (
            f"ringkasan_inti terlalu pendek ({len(ring)} karakter, "
            f"minimal {PANJANG_MIN_RINGKASAN})"
        )

    n_ring, n_judul = _normalkan(ring), _normalkan(judul)
    if n_ring == n_judul or (n_judul and n_ring in n_judul):
        return "ringkasan_inti hanya mengulang judul, bukan meringkas isi"

    gema = [f for f in _GEMA_INSTRUKSI if f in ring.lower()]
    if gema:
        return (
            "ringkasan_inti menguraikan instruksi, bukan isi berita "
            f"(memuat: {', '.join(gema)})"
        )

    if teks_sumber:
        # Derau dibuang lebih dulu; yang diperiksa tinggal calon nama sistem.
        # Pembersihan ini mengubah `hasil` di tempat, jadi entitas yang tersimpan
        # ke database sudah bersih tanpa perlu langkah terpisah di pemanggil.
        hasil.entitas_alutsista = bersihkan_entitas(hasil.entitas_alutsista)
        palsu = entitas_mengarang(hasil.entitas_alutsista, teks_sumber)
        if palsu:
            return (
                "entitas_alutsista memuat nama yang tidak ada di teks sumber: "
                + ", ".join(palsu)
            )

    return None


# --- Laporan mingguan -----------------------------------------------------
#
# Kegagalan yang ditangkap di sini TERAMATI NYATA pada laporan mingguan
# pertama (periode 17-23 Agustus 2026, qwen3:8b, 30 ringkasan sebagai bahan).
# Model tidak menyintesis pola sama sekali; ia MENDESKRIPSIKAN bahan yang
# diberikan, lalu mengulanginya satu per satu:
#
#   "Konten yang Anda berikan terdiri dari 30 poin berita terkait pertahanan
#    ... Berikut ringkasan singkat dari tiap poin: 1. **Kerja Sama Militer
#    dan Teknologi**: ... 2. **India dan Jepang**: ..."
#
# Ini varian dari _GEMA_INSTRUKSI di atas, tapi tidak tertangkap olehnya:
# frasanya beda, panjangnya 3.000+ karakter (jadi lolos ambang panjang), dan
# bentuk Pydantic-nya sah. Yang membedakannya dari sintesis sungguhan adalah
# STRUKTURnya (daftar bernomor) dan pembukaannya (menyapa pemberi tugas).
#
# Akibatnya bukan cuma isi yang salah: penanda markdown `**` ikut tersimpan
# dan tampil apa adanya sebagai bintang di dashboard, karena panel merender
# teks polos, bukan markdown.

# Sintesis 1-2 paragraf. Ringkasan per-artikel yang sah berkisar 573-1463
# karakter (lihat PANJANG_MIN_RINGKASAN); 2.000 memberi ruang lapang untuk
# dua paragraf sambil tetap jauh di bawah dump 3.000+ karakter yang teramati.
PANJANG_MAKS_LAPORAN = 2000

_GEMA_TUGAS_MINGGUAN = (
    "konten yang anda berikan",
    "yang anda berikan",
    "berikut ringkasan singkat",
    "berikut adalah ringkasan",
    "tiap poin",
    "setiap poin",
    "poin berita",
    "daftar berikut",
)

# Baris yang dimulai angka+titik/kurung. 3 baris semacam itu berarti model
# menyusun DAFTAR, bukan paragraf sintesis. Dua masih mungkin kebetulan
# (mis. menyebut "2. " di tengah kalimat), tiga tidak.
_POLA_DAFTAR_BERNOMOR = re.compile(r"(?:^|\n)\s*\d+[.)]\s+")
MAKS_BARIS_BERNOMOR = 2


def periksa_laporan_mingguan(hasil: HasilLaporanMingguan) -> str | None:
    """Kembalikan alasan kegagalan, atau None bila sintesis mingguan wajar."""
    ring = hasil.ringkasan.strip()

    if not ring:
        return "ringkasan mingguan kosong"

    if len(ring) > PANJANG_MAKS_LAPORAN:
        return (
            f"ringkasan mingguan terlalu panjang ({len(ring)} karakter, "
            f"maksimal {PANJANG_MAKS_LAPORAN}), menandakan model mendaftar "
            "ulang tiap berita alih-alih menyimpulkan pola"
        )

    gema = [f for f in _GEMA_TUGAS_MINGGUAN if f in ring.lower()]
    if gema:
        return (
            "ringkasan mingguan mendeskripsikan bahan yang diberikan, bukan "
            f"menyimpulkan pola (memuat: {', '.join(gema)})"
        )

    bernomor = len(_POLA_DAFTAR_BERNOMOR.findall(ring))
    if bernomor > MAKS_BARIS_BERNOMOR:
        return (
            f"ringkasan mingguan disusun sebagai daftar bernomor ({bernomor} "
            "butir), bukan paragraf sintesis"
        )

    if "**" in ring or "##" in ring:
        return (
            "ringkasan mingguan memuat penanda markdown (** atau ##); panel "
            "merender teks polos, jadi penanda itu akan tampil apa adanya"
        )

    return None


# --- Lampiran laporan mingguan (Nota Dinas) --------------------------------
#
# Pemeriksaan di sini SENGAJA sekasar pemeriksaan lain di modul ini: bentuk
# Pydantic (list[str], min 1 item) sudah dijamin skema, yang dicek di sini
# hanya kegagalan tak terbantahkan -- butir kosong/generik, atau daftar yang
# jelas terlalu pendek untuk disebut "3-5 butir" seperti diminta prompt.

_MIN_BUTIR_FAKTA = 2
_MIN_BUTIR_ANALISIS = 2
_MAKS_PANJANG_BUTIR = 600


def _periksa_daftar_butir(
    butir: list[str], nama_field: str, minimal: int
) -> str | None:
    if len(butir) < minimal:
        return f"{nama_field} hanya {len(butir)} butir (minimal {minimal})"
    for b in butir:
        bersih = b.strip()
        if not bersih or _normalkan(bersih) in _LABEL_GENERIK:
            return f"{nama_field} memuat butir kosong atau generik"
        if len(bersih) > _MAKS_PANJANG_BUTIR:
            return (
                f"{nama_field} memuat butir terlalu panjang ({len(bersih)} "
                f"karakter), menandakan model mendaftar ulang alih-alih "
                "menulis satu butir ringkas"
            )
        if "**" in bersih or "##" in bersih:
            return f"{nama_field} memuat penanda markdown (** atau ##)"
    return None


def periksa_fakta_topik(hasil: HasilFaktaTopik) -> str | None:
    return _periksa_daftar_butir(hasil.fakta, "fakta", _MIN_BUTIR_FAKTA)


def periksa_kelebihan_kekurangan(hasil: HasilKelebihanKekurangan) -> str | None:
    return _periksa_daftar_butir(
        hasil.kelebihan, "kelebihan", _MIN_BUTIR_ANALISIS
    ) or _periksa_daftar_butir(hasil.kekurangan, "kekurangan", _MIN_BUTIR_ANALISIS)


def periksa_perbandingan_benefit(hasil: HasilPerbandinganBenefit) -> str | None:
    return _periksa_daftar_butir(
        hasil.perbandingan, "perbandingan", 1
    ) or _periksa_daftar_butir(hasil.benefit, "benefit", _MIN_BUTIR_ANALISIS)


def periksa_kesimpulan_saran_topik(hasil: HasilKesimpulanSaranTopik) -> str | None:
    kesimpulan = hasil.kesimpulan.strip()
    saran = hasil.saran.strip()
    if not kesimpulan or _normalkan(kesimpulan) in _LABEL_GENERIK:
        return "kesimpulan kosong atau generik"
    if not saran or _normalkan(saran) in _LABEL_GENERIK:
        return "saran kosong atau generik"
    if "**" in kesimpulan or "##" in kesimpulan or "**" in saran or "##" in saran:
        return "kesimpulan/saran memuat penanda markdown (** atau ##)"
    return None


def periksa_fakta(fakta: Fakta) -> str | None:
    """Kembalikan alasan kegagalan, atau None bila ekstraksi wajar."""
    cacat = [
        nama
        for nama, nilai in fakta.model_dump().items()
        if _normalkan(str(nilai)) in _LABEL_GENERIK
    ]
    if cacat:
        return (
            f"unsur {', '.join(cacat)} berisi label generik, bukan isi sebenarnya"
        )
    return None
