"""Kasus jebakan filter_negara.py, dipindah dari crawler/uji_filter.py.

Kasusnya bukan karangan — semuanya kejadian nyata yang pernah menipu filter
ini pada Siklus 2/4 (lihat catatan pengukuran di crawler/uji_filter.py).
Lapis regresi terhadap data DATABASE tetap tinggal di sana; yang dipindah ke
sini hanya kasus yang murni (tanpa koneksi database).
"""

from __future__ import annotations

from crawler.filter_negara import cocok_negara, tentukan_peran

# (label, judul, teks, harapan {kode_iso: harus_ada})
KASUS = [
    (
        "false positive Siklus 2 — Thales Australia",
        "Thales Australia whips together armed UGV",
        "The Australian Army received the new vehicle from Thales Australia "
        "for evaluation at Puckapunyal.",
        {"FRA": False, "AUS": True},
    ),
    (
        "nama laut, bukan negara",
        "US Navy destroyer transits South China Sea",
        "The destroyer conducted a freedom of navigation operation in the "
        "South China Sea near disputed features.",
        {"CHN": False},
    ),
    (
        "Tiongkok disebut sungguhan di luar nama laut",
        "Beijing unveils J-20 upgrade",
        "China displayed an upgraded J-20 fighter. Analysts watching the "
        "South China Sea noted the deployment range.",
        {"CHN": True},
    ),
    (
        "nama samudra, bukan negara",
        "French carrier group enters Indian Ocean",
        "The Charles de Gaulle carrier strike group entered the Indian Ocean "
        "for a scheduled deployment.",
        {"IND": False, "FRA": True},
    ),
    (
        "maskapai sipil, bukan pertahanan",
        "Qatar Airways expands widebody fleet",
        "Qatar Airways signed an order for additional widebody aircraft at "
        "the airshow.",
        {"QAT": False},
    ),
    (
        "regresi pembobotan pelaku — Scorpene",
        "PT PAL Cuts First Steel for Indonesia's Scorpene Evolved Submarine",
        "Naval Group of France and PT PAL began construction. Indonesia "
        "previously operated submarines built with South Korea's Hanwha and "
        "DSME, and South Korea remains a partner.",
        {"FRA": True, "IDN": True},
    ),
    (
        "FREMM tidak menarik Italia tanpa penyebutan Italia",
        "French Navy commissions new FREMM frigate",
        "The FREMM multipurpose frigate was delivered by Naval Group to the "
        "French Navy at Brest.",
        {"FRA": True, "ITA": False},
    ),
]


def test_kasus_jebakan_negara():
    gagal = []
    for label, judul, teks, harapan in KASUS:
        hasil = cocok_negara(judul, teks)
        for kode, harus_ada in harapan.items():
            ada = kode in hasil
            if ada != harus_ada:
                gagal.append(
                    f"[{label}] {kode} seharusnya "
                    f"{'ADA' if harus_ada else 'TIDAK ADA'}, nyatanya "
                    f"{'ada' if ada else 'tidak ada'} (pemicu: {hasil.get(kode, [])})"
                )
    assert not gagal, "\n".join(gagal)


def test_regresi_pembobotan_pelaku_scorpene():
    """Bug Siklus 2: menghitung jumlah pemicu memilih KOR sebagai pelaku,
    padahal Scorpène ada di JUDUL dan jelas subjeknya adalah Prancis."""
    _, judul, teks, _ = KASUS[5]
    cocokan = cocok_negara(judul, teks)
    peran = tentukan_peran(cocokan, judul)
    assert peran.get("FRA") == "pelaku", (
        f"pelaku seharusnya FRA, nyatanya {peran}"
    )
