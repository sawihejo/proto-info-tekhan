"""Kasus jebakan filter_topik.py, dipindah dari crawler/uji_filter.py.

Seluruh judul diambil APA ADANYA dari feed CNN Indonesia dan Korea Herald
saat sumbernya diuji (Siklus 5), atau dari antrean produksi nyata (kasus
wajib militer idola K-pop, Siklus 6). Bukan string uji buatan.
"""

from __future__ import annotations

from crawler.filter_topik import pemicu_topik

# (label, judul, harus_lolos)
KASUS = [
    (
        "TNI kirim kapal rumah sakit",
        "TNI AD Kirim Kapal Rumah Sakit ke NTT, TNI AL Mobilisasi 5 KRI",
        True,
    ),
    (
        "Kemhan jual KRI",
        "Kemhan Ungkap Alasan Pemerintah Akan Jual KRI Ki Hajar Dewantara",
        True,
    ),
    # Positif palsu yang ditemukan pengukuran: "mabes" menyalakan Mabes POLRI.
    (
        "Mabes Polri bukan militer",
        "Polri Tegaskan Penetapan Febrie Tersangka Usai Kantongi 2 Alat Bukti",
        False,
    ),
    # Negatif palsu yang ditemukan pengukuran: hanya ada "defense ministry".
    (
        "Menteri pertahanan Korea",
        "Defense Minister shares N. Korea nuke estimate above Trump's",
        True,
    ),
    (
        "Senjata nuklir",
        "What is behind Trump's '57 North Korean nuclear weapons' remark",
        True,
    ),
    # "nuklir" tanpa konteks militer harus tetap ditolak — kata kuncinya
    # dibatasi frasa lengkap, bukan kata "nuclear" telanjang.
    (
        "Nuklir sipil (SMR)",
        "Why Gates' visit matters for Korea's SMR ambitions",
        False,
    ),
    ("Gempa", "Update Korban Gempa NTT: 72 Meninggal Dunia, 900 Luka-luka", False),
    (
        "Korupsi",
        "FOTO: Eks Kakanwil Pajak Haniv Ditahan KPK dalam Kasus Gratifikasi",
        False,
    ),
    (
        "Cuaca",
        "Pramono Perintahkan Modifikasi Cuaca Jakarta Jumat: Besok Ada Awan",
        False,
    ),
    (
        "Hiburan",
        "RM, J-Hope of BTS face criticism after attending Chris Brown concert",
        False,
    ),
    ("Gim", "Nexon launches W250b hunt for next global game IP", False),
    (
        "Ponsel",
        "Samsung to push smartphone volumes despite profit squeeze: mobile chief",
        False,
    ),
    # Ditemukan 21 Agustus 2026 dari antrean nyata: "military" sendirian
    # meloloskan wajib militer idola K-pop, topik reguler media Korea.
    (
        "Wajib militer idola K-pop",
        "Seventeen's Vernon releases farewell single ahead of military enlistment",
        False,
    ),
]


def test_kasus_jebakan_topik():
    gagal = []
    for label, judul, harus_lolos in KASUS:
        pemicu = pemicu_topik(judul)
        lolos = bool(pemicu)
        if lolos != harus_lolos:
            gagal.append(
                f"[{label}] seharusnya {'LOLOS' if harus_lolos else 'DITOLAK'}, "
                f"nyatanya {'lolos' if lolos else 'ditolak'} (pemicu: {pemicu})"
            )
    assert not gagal, "\n".join(gagal)
