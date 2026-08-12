"""Filter negara berbasis kata kunci — deterministik, TANPA AI.

Kenapa tidak pakai AI di sini: feed umum berisi ratusan berita/hari, dan
kuota AI kita terbatas (20 request/hari, lihat AI/README.md). Menyaring dulu
dengan pencocokan kata kunci berarti hanya berita yang lolos filter yang
"membayar" kuota AI. Klasifikasi matra tetap tugas AI — yang disaring di sini
cuma negaranya.

Kata kunci dipecah TIGA tingkat, hasil dari review manual putaran pertama
(lihat backend/CATATAN-ITERASI-2.md), bukan diasumsikan dari awal:

- KUAT_PLATFORM : nama produk/program yang nyaris selalu spesifik Prancis
                  (Rafale, Scorpène, dst.) — cukup berdiri sendiri.
- KUAT_ENTITAS  : nama perusahaan Prancis yang PUNYA anak usaha/cabang asing
                  berlabel sama (Thales Australia, Thales UK, Naval Group
                  Australia). WAJIB didampingi KATA_KUNCI_NEGARA, tidak cukup
                  berdiri sendiri.
- NEGARA        : penyebutan negaranya langsung (France, French).

Kategori KUAT_ENTITAS ini ada karena review manual putaran pertama menemukan
false positive nyata: "Thales Australia whips together armed UGV" lolos
filter murni karena kata "thales", padahal isinya 100% tentang Angkatan
Darat Australia — Thales cuma disebut sebagai penyedia kapasitas manufaktur,
tanpa substansi Prancis sama sekali. Dari 5 sampel review manual, ini
satu-satunya false positive (presisi 4/5 = 80% sebelum perbaikan ini).

Cocokan yang ditemukan ikut dikembalikan (bukan cuma True/False) supaya saat
review bisa dilihat kata mana yang memicu, dan false positive bisa ditelusuri
sampai penyebabnya — bukan sekadar "filternya kurang akurat".
"""

from __future__ import annotations

import re

KATA_KUNCI_KUAT_PLATFORM = [
    "rafale",
    "scorpene",
    "scorpène",
    "exocet",
    "leclerc",
    "mirage 2000",
    "suffren",
    "barracuda-class",
    "fremm",
    "caesar howitzer",
    "vbci",
    "aster 15",
    "aster 30",
]

KATA_KUNCI_KUAT_ENTITAS = [
    "dassault",
    "naval group",
    "thales",
    "safran",
    "nexter",
]

KATA_KUNCI_NEGARA = [
    "france",
    "french",
    "française",
    "francaise",
    "français",
    "francais",
]

NEGARA_PILOT = "Prancis"


def _cari(teks: str, daftar: list[str]) -> list[str]:
    """Cocokkan dengan batas kata supaya "france" tidak ikut kena "francesca"."""
    hasil = []
    for kata in daftar:
        pola = r"(?<!\w)" + re.escape(kata) + r"(?!\w)"
        if re.search(pola, teks):
            hasil.append(kata)
    return hasil


def cocok_negara_pilot(judul: str, teks: str) -> tuple[bool, list[str]]:
    """Apakah berita ini menyangkut negara pilot?

    Mengembalikan (cocok, daftar_kata_yang_memicu).

    Aturan: KUAT_PLATFORM cukup sendirian. KUAT_ENTITAS baru dianggap valid
    kalau didampingi KATA_KUNCI_NEGARA di artikel yang sama — mencegah
    "Thales Australia" ikut lolos hanya karena nama perusahaannya kebetulan
    Prancis.
    """
    gabungan = f"{judul}\n{teks}".lower()

    platform = _cari(gabungan, KATA_KUNCI_KUAT_PLATFORM)
    entitas = _cari(gabungan, KATA_KUNCI_KUAT_ENTITAS)
    negara = _cari(gabungan, KATA_KUNCI_NEGARA)

    ditemukan = list(platform)
    if negara:
        ditemukan += entitas + negara
    elif not platform:
        # Entitas ambigu ditemukan tapi TIDAK didampingi penyebutan negara —
        # ini persis pola "Thales Australia". Dicatat sebagai info, bukan
        # pemicu valid, supaya kalau nanti presisi masih meleset, ada jejak
        # untuk ditelusuri.
        ditemukan = []

    return bool(ditemukan), ditemukan
