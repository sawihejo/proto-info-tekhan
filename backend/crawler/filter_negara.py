"""Filter negara berbasis kata kunci — deterministik, TANPA AI.

Kenapa tidak pakai AI di sini: feed umum berisi ratusan berita/hari, dan
kuota AI kita terbatas (20 request/hari, lihat AI/README.md). Menyaring dulu
dengan pencocokan kata kunci berarti hanya berita yang lolos filter yang
"membayar" kuota AI. Klasifikasi matra tetap tugas AI — yang disaring di sini
cuma negaranya.

Kata kunci dipisah dua tingkat supaya presisinya bisa diukur, bukan ditebak:
- KUAT  : nama entitas yang nyaris pasti merujuk Prancis (Rafale, Dassault).
- NEGARA: penyebutan negaranya langsung (France, French).

Cocokan yang ditemukan ikut dikembalikan (bukan cuma True/False) supaya saat
review bisa dilihat kata mana yang memicu, dan false positive bisa ditelusuri
sampai penyebabnya — bukan sekadar "filternya kurang akurat".
"""

from __future__ import annotations

import re

# Entitas/platform yang spesifik Prancis. Sengaja TIDAK memasukkan yang
# multinasional (Airbus A400M, MBDA Meteor, Eurofighter) walau ada andil
# Prancis di dalamnya — itu sumber false positive yang sulit dibedakan tanpa
# membaca isinya, dan justru itulah tugas tahap AI nanti.
KATA_KUNCI_KUAT = [
    "rafale",
    "dassault",
    "naval group",
    "thales",
    "safran",
    "nexter",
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
    """
    gabungan = f"{judul}\n{teks}".lower()
    ditemukan = _cari(gabungan, KATA_KUNCI_KUAT) + _cari(gabungan, KATA_KUNCI_NEGARA)
    return bool(ditemukan), ditemukan
