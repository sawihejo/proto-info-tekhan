"""Katalog kueri GDELT per negara.

DIKURASI, BUKAN DIBANGKITKAN OTOMATIS
Menurunkan kueri dari seluruh `PROFIL.platform` akan menghasilkan ratusan
kueri, dan tiap kueri berharga 6 detik karena batas laju GDELT. Sapuan penuh
akan makan berjam-jam untuk hasil yang sebagian besar nihil. Jadi tiap negara
diberi 2-3 kueri yang paling mungkin berbuah, dipilih dari platform yang
memang muncul di berita kerja sama dengan Indonesia (brief bagian 3).

SETIAP KUERI MEMAKSA KATA "Indonesia"
Bukan penghematan, tapi syarat kebenaran. Tanpa itu, sapuan RUS akan
tenggelam dalam liputan perang Ukraina dan sapuan CHN dalam sengketa Laut
Cina Selatan — ribuan artikel yang tidak ada hubungannya dengan kerja sama
pertahanan Indonesia, yang justru jadi ruang lingkup proyek ini.

SINTAKS SENGAJA DIBATASI
Hanya pola yang sudah diverifikasi manual: frasa dalam tanda kutip digabung
kata polos (implisit AND). Operator lain — `domain:`, `sourcelang:`, `OR`
bertingkat — TIDAK dipakai sebelum diuji satu per satu, karena GDELT membalas
kueri cacat dengan HTTP 200 berisi pesan teks, bukan error yang jelas.
"""

from __future__ import annotations

from .filter_negara import PETA_PROFIL

KUERI_PRIORITAS: dict[str, list[str]] = {
    "FRA": [
        '"Rafale" Indonesia',
        '"Scorpene" Indonesia',
        '"Naval Group" Indonesia',
    ],
    "TUR": [
        '"KAAN" Indonesia',
        '"Bayraktar" Indonesia',
        '"Kaplan" Indonesia',
    ],
    "KOR": [
        '"KF-21" Indonesia',
        '"Hanwha" Indonesia',
        '"Daewoo" Indonesia submarine',
    ],
    "USA": [
        '"F-15EX" Indonesia',
        '"Black Hawk" Indonesia',
    ],
    "RUS": [
        '"Su-57" Indonesia',
        '"S-400" Indonesia',
        '"Sukhoi" Indonesia',
    ],
    "IND": [
        '"BrahMos" Indonesia',
        '"Tejas" Indonesia',
    ],
    "QAT": [
        '"Barzan" Indonesia',
        '"Mirage 2000" Indonesia Qatar',
    ],
    "ITA": [
        '"Fincantieri" Indonesia',
        '"PPA" Indonesia frigate',
    ],
    "CHN": [
        '"Norinco" Indonesia',
        '"CH-4" Indonesia drone',
    ],
    "AUS": [
        '"Bushmaster" Indonesia',
        '"Lombok Treaty" defence',
    ],
    # IDN sengaja tidak punya kueri sendiri: seluruh kueri di atas sudah
    # memaksa kata "Indonesia", jadi menambah sapuan khusus Indonesia hanya
    # akan mengembalikan irisan yang sama dengan ongkos permintaan berlipat.
}


def kueri_untuk(kode: str) -> list[str]:
    """Kueri untuk satu negara.

    Negara tanpa entri kurasi jatuh ke platform pertamanya di PROFIL —
    cadangan supaya menambah negara baru di filter_negara.py tidak diam-diam
    menghasilkan sapuan kosong tanpa peringatan.
    """
    if kode in KUERI_PRIORITAS:
        return KUERI_PRIORITAS[kode]
    profil = PETA_PROFIL.get(kode)
    if profil is None:
        return []
    return [f'"{p}" Indonesia' for p in profil.platform[:2]]


def semua_kueri(kode_negara: list[str] | None = None) -> list[tuple[str, str]]:
    """Pasangan (kode_negara, kueri) untuk sapuan.

    Tanpa argumen: seluruh negara yang punya kueri. Urutannya mengikuti
    KUERI_PRIORITAS supaya sapuan yang terpotong batas permintaan tetap
    menyelesaikan negara demi negara, bukan berhenti di tengah-tengah semua.
    """
    kode_dipakai = kode_negara or list(KUERI_PRIORITAS)
    return [(k, q) for k in kode_dipakai for q in kueri_untuk(k)]
