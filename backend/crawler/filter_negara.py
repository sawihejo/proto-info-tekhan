"""Filter negara berbasis kata kunci — deterministik, TANPA AI.

Kenapa tidak pakai AI di sini: feed umum berisi ratusan berita/hari. Menyaring
dulu dengan pencocokan kata kunci berarti hanya berita yang lolos filter yang
"membayar" waktu inferensi AI. Klasifikasi matra & bentuk kerja sama tetap
tugas AI — yang disaring di sini cuma negaranya.

Kata kunci tiap negara dipecah TIGA tingkat, hasil review manual putaran
pertama (lihat backend/CATATAN-ITERASI-2.md), bukan diasumsikan dari awal:

- PLATFORM : nama produk/program yang nyaris selalu spesifik negara itu
             (Rafale, KF-21, Bayraktar) — cukup berdiri sendiri.
- ENTITAS  : nama perusahaan/lembaga yang PUNYA cabang asing berlabel sama
             (Thales Australia, Naval Group Australia, Boeing Australia).
             WAJIB didampingi kata kunci NEGARA, tidak cukup sendirian.
- NEGARA   : penyebutan negaranya langsung (France, French).

Tingkat ENTITAS ada karena review manual menemukan false positive nyata:
"Thales Australia whips together armed UGV" lolos filter murni karena kata
"thales", padahal isinya 100% tentang Angkatan Darat Australia — Thales cuma
disebut sebagai penyedia manufaktur, tanpa substansi Prancis sama sekali.
Dari 5 sampel review manual, ini satu-satunya false positive (presisi 4/5 =
80% sebelum perbaikan ini, 5/5 sesudahnya).

Cocokan yang ditemukan ikut dikembalikan (bukan cuma True/False) supaya saat
review bisa dilihat kata mana yang memicu, dan false positive bisa ditelusuri
sampai penyebabnya — bukan sekadar "filternya kurang akurat".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ProfilNegara:
    """Definisi satu negara yang dipantau."""

    kode_iso: str
    nama: str
    lat: float
    lng: float
    konteks: str
    platform: list[str] = field(default_factory=list)
    entitas: list[str] = field(default_factory=list)
    negara: list[str] = field(default_factory=list)


# Cakupan tahap ini: Indonesia (poros analisis) + 4 negara mitra. Sengaja belum
# 10 negara penuh seperti brief bagian 3 — tiap negara butuh verifikasi kata
# kunci terhadap feed nyata, dan menambah semuanya sekaligus berarti tidak ada
# yang sempat diperiksa presisinya. Sisanya menyusul setelah pola kata kuncinya
# terbukti pada empat ini.
PROFIL: list[ProfilNegara] = [
    ProfilNegara(
        kode_iso="IDN",
        nama="Indonesia",
        lat=-2.5,
        lng=118.0,
        konteks="Poros analisis — pengembangan alutsista domestik dan mitra utama.",
        platform=[
            "pt pal", "pt pindad", "pindad", "pt dirgantara", "ptdi",
            "pt len", "anoa", "harimau medium tank", "kapal cepat rudal",
        ],
        entitas=["tni", "kri", "kemhan"],
        negara=["indonesia", "indonesian", "jakarta"],
    ),
    ProfilNegara(
        kode_iso="FRA",
        nama="Prancis",
        lat=46.6,
        lng=2.4,
        konteks=(
            "Jet tempur Rafale, kapal selam Scorpène (Naval Group–PT PAL), "
            "MRO alutsista, produksi bersama Thales–PT Len."
        ),
        platform=[
            "rafale", "scorpene", "scorpène", "exocet", "leclerc",
            "mirage 2000", "suffren", "barracuda-class", "fremm",
            "caesar howitzer", "vbci", "aster 15", "aster 30",
        ],
        entitas=["dassault", "naval group", "thales", "safran", "nexter"],
        negara=[
            "france", "french", "française", "francaise", "français", "francais",
        ],
    ),
    ProfilNegara(
        kode_iso="TUR",
        nama="Turki",
        lat=39.0,
        lng=35.2,
        konteks=(
            "Jet tempur KAAN generasi 5.0, Tank Kaplan MT (Harimau), drone "
            "Anka, modernisasi kapal selam kelas Reis/Attack."
        ),
        platform=[
            "kaan", "kaplan mt", "bayraktar", "akinci", "anka", "altay",
            "tcg anadolu", "atmaca", "hisar", "korkut",
        ],
        entitas=["aselsan", "baykar", "roketsan", "tusas", "havelsan", "stm"],
        negara=["turkey", "turkish", "türkiye", "turkiye", "ankara"],
    ),
    ProfilNegara(
        kode_iso="KOR",
        nama="Korea Selatan",
        lat=36.5,
        lng=127.9,
        konteks=(
            "Jet tempur KF-21 Boramae, produksi kapal selam (PT PAL–Daewoo/"
            "Hanwha), kemitraan strategis pertahanan-AI."
        ),
        platform=[
            "kf-21", "boramae", "kss-iii", "chang bogo", "k2 black panther",
            "k9 thunder", "fa-50", "t-50 golden eagle", "cheongung",
        ],
        entitas=["hanwha", "daewoo shipbuilding", "dsme", "lig nex1", "hyundai heavy"],
        negara=["south korea", "korean", "republic of korea", "seoul"],
    ),
    ProfilNegara(
        kode_iso="USA",
        nama="Amerika Serikat",
        lat=39.8,
        lng=-98.6,
        konteks=(
            "Major Defense Cooperation Partnership (April 2026): modernisasi, "
            "pelatihan, latihan operasional bersama."
        ),
        platform=[
            "f-16", "f-15", "f-35", "ch-47", "chinook", "ah-64", "apache",
            "uh-60", "black hawk", "himars", "javelin", "patriot missile",
            "abrams", "poseidon p-8",
        ],
        entitas=[
            "lockheed martin", "boeing", "raytheon", "northrop grumman",
            "general dynamics", "pentagon",
        ],
        negara=["united states", "u.s.", "us military", "american", "washington"],
    ),
    # -----------------------------------------------------------------------
    # Negara cakupan brief bagian 3 yang BELUM punya kata kunci crawler.
    #
    # Sengaja terdaftar tanpa platform/entitas/negara: dengan daftar kosong,
    # cocok_negara() tidak akan pernah memilihnya, jadi crawler berperilaku
    # persis seperti sebelumnya dan presisi filter tidak berubah sedikit pun.
    #
    # Kenapa tetap didaftarkan: entri ini yang membuat barisnya ada di tabel
    # `negara`, sehingga (a) globe bisa menggambar seluruh negara cakupan, dan
    # (b) admin bisa memasukkan berita manual tentang Jepang/India/Australia
    # tanpa lebih dulu menunggu kata kuncinya diverifikasi. Tanpa ini, panel
    # admin hanya bisa mengaitkan berita ke 5 negara — pembatasan yang datang
    # dari kesiapan crawler, bukan dari cakupan proyeknya.
    #
    # Kata kunci menyusul per negara setelah diverifikasi terhadap feed nyata,
    # dengan cara yang sama seperti lima negara di atas.
    # -----------------------------------------------------------------------
    ProfilNegara(
        kode_iso="RUS",
        nama="Rusia",
        lat=61.5,
        lng=90.0,
        konteks=(
            "Potensi akuisisi Su-57 dan sistem hanud S-400, kerja sama "
            "historis sejak era Soviet."
        ),
    ),
    ProfilNegara(
        kode_iso="IND",
        nama="India",
        lat=22.4,
        lng=78.9,
        konteks=(
            "Pengadaan rudal BrahMos sebagai bagian sistem penangkalan "
            "berlapis Indonesia."
        ),
    ),
    ProfilNegara(
        kode_iso="QAT",
        nama="Qatar",
        lat=25.3,
        lng=51.2,
        konteks=(
            "Perjanjian kerja sama strategis dengan Barzan Holdings, joint "
            "venture industri pertahanan."
        ),
    ),
    ProfilNegara(
        kode_iso="ITA",
        nama="Italia",
        lat=42.8,
        lng=12.6,
        konteks=(
            "Kapal patroli/tempur PPA (Fincantieri), pengalihan kapal induk "
            "Giuseppe Garibaldi."
        ),
    ),
    ProfilNegara(
        kode_iso="CHN",
        nama="Tiongkok",
        lat=35.9,
        lng=104.2,
        konteks=(
            "Mitra kerja sama pertahanan aktif di tengah dinamika Indo-Pasifik."
        ),
    ),
    ProfilNegara(
        kode_iso="AUS",
        nama="Australia",
        lat=-25.3,
        lng=133.8,
        konteks=(
            "Latihan militer bersama rutin dan kerangka keamanan Lombok "
            "Treaty / DCA."
        ),
    ),
]

PETA_PROFIL: dict[str, ProfilNegara] = {p.kode_iso: p for p in PROFIL}


def _cari(teks: str, daftar: list[str]) -> list[str]:
    """Cocokkan dengan batas kata supaya "france" tidak ikut kena "francesca"."""
    hasil = []
    for kata in daftar:
        pola = r"(?<!\w)" + re.escape(kata) + r"(?!\w)"
        if re.search(pola, teks):
            hasil.append(kata)
    return hasil


def cocok_negara(judul: str, teks: str) -> dict[str, list[str]]:
    """Negara mana saja yang disinggung berita ini?

    Mengembalikan {kode_iso: [kata yang memicu]}. Kosong bila tidak ada.

    Aturan per negara: PLATFORM cukup sendirian. ENTITAS baru dianggap valid
    kalau didampingi kata kunci NEGARA di artikel yang sama — mencegah
    "Thales Australia" ikut lolos hanya karena nama perusahaannya Prancis.
    """
    gabungan = f"{judul}\n{teks}".lower()
    hasil: dict[str, list[str]] = {}

    for profil in PROFIL:
        platform = _cari(gabungan, profil.platform)
        entitas = _cari(gabungan, profil.entitas)
        negara = _cari(gabungan, profil.negara)

        ditemukan = list(platform)
        if negara:
            ditemukan += entitas + negara
        elif not platform:
            # Entitas ambigu tanpa penyebutan negara — pola "Thales Australia".
            # Dibuang, bukan diterima setengah hati.
            ditemukan = []

        if ditemukan:
            hasil[profil.kode_iso] = ditemukan

    return hasil


# Bobot bukti untuk menentukan negara mana yang jadi subjek berita.
# Angkanya dipilih supaya SATU kecocokan di judul selalu mengalahkan berapa pun
# banyaknya penyebutan di badan teks — lihat alasannya di tentukan_peran().
BOBOT_JUDUL = 10
BOBOT_PLATFORM = 3
BOBOT_LAIN = 1


def tentukan_peran(cocokan: dict[str, list[str]], judul: str = "") -> dict[str, str]:
    """Bagi negara yang cocok menjadi satu 'pelaku' dan sisanya 'terlibat'.

    Heuristik, bukan kebenaran — tapi heuristik yang sudah diperbaiki sekali.

    Versi pertama sekadar menghitung JUMLAH pemicu, dan itu terbukti salah pada
    kasus nyata: artikel "PT PAL Cuts First Steel for Indonesia's Scorpène
    Evolved Submarine" menghasilkan pelaku = Korea Selatan, karena artikelnya
    menyinggung Hanwha/DSME/South Korea (3 pemicu, latar belakang kapal selam
    Indonesia terdahulu) sementara Prancis cuma memicu "scorpene" (2 pemicu) —
    padahal Scorpène justru ada di JUDUL dan jelas subjek beritanya.

    Sekarang bukti ditimbang, bukan dihitung:
    - kecocokan di JUDUL dinilai jauh lebih berat. Judul adalah pernyataan
      redaksi tentang apa isi beritanya; nama yang muncul di sana hampir selalu
      subjeknya, sementara nama di badan teks sering cuma latar.
    - nama PLATFORM dinilai lebih berat daripada nama perusahaan atau negara.
      "Scorpène" menandakan berita tentang kapal selam itu; "Hanwha" bisa saja
      cuma perusahaan yang kebetulan disebut.

    Indonesia diperlakukan khusus: proyek ini menganalisis kerja sama DARI
    sudut pandang Indonesia (brief bagian 1), jadi kalau Indonesia disebut
    bersama negara lain, negara MITRA-nya yang jadi pelaku — Indonesia
    dicatat sebagai pihak terlibat.
    """
    if not cocokan:
        return {}

    judul_kecil = judul.lower()

    def skor(kode: str) -> int:
        profil = PETA_PROFIL.get(kode)
        total = 0
        for kata in cocokan[kode]:
            nilai = BOBOT_PLATFORM if profil and kata in profil.platform else BOBOT_LAIN
            if kata in judul_kecil:
                nilai += BOBOT_JUDUL
            total += nilai
        return total

    kandidat = [k for k in cocokan if k != "IDN"] or list(cocokan)
    pelaku = max(kandidat, key=skor)

    return {kode: ("pelaku" if kode == pelaku else "terlibat") for kode in cocokan}


# --- Kompatibilitas mundur -------------------------------------------------
# Dipertahankan supaya kode/tes lama yang memanggil versi satu-negara tidak
# langsung pecah saat filter ini diperluas.

NEGARA_PILOT = "Prancis"


def cocok_negara_pilot(judul: str, teks: str) -> tuple[bool, list[str]]:
    """Versi lama: khusus Prancis. Pakai `cocok_negara()` untuk kode baru."""
    hasil = cocok_negara(judul, teks)
    pemicu = hasil.get("FRA", [])
    return bool(pemicu), pemicu
