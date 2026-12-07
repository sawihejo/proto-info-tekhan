"""Verifikasi filter negara terhadap data nyata, bukan string uji buatan.

Dipakai setiap kali kata kunci di filter_negara.py diubah. Dua lapis:

1. `bandingkan_terhadap_catatan()` — regresi atas berita yang SUDAH tersimpan.
   Baseline "sebelum"-nya sudah ada tanpa perlu disiapkan: kolom
   `berita.catatan_filter` membekukan kata pemicu apa adanya saat ingest.
   Jadi tidak ada salinan PROFIL lama yang harus dirawat, dan baseline-nya
   mustahil ketinggalan zaman.

2. `kasus_jebakan()` — kasus yang sudah pernah menipu filter ini, ditulis
   sebagai tes tetap. Isinya bukan karangan: "Thales Australia" adalah false
   positive nyata dari review manual Siklus 2, dan Scorpène/PT PAL adalah
   kasus yang membongkar bug pembobotan `tentukan_peran()`.

Kenapa bukan pytest: proyek ini belum punya test suite sama sekali, dan
menambah kerangka pengujian di tengah Siklus 4 berarti dua hal baru yang
harus dipahami sekaligus. Modul ini dijalankan lewat CLI crawler yang sudah
ada, sama seperti perintah `status`.

Siklus 6: pytest akhirnya dipasang (lihat backend/tests/), dan kasus lapis 2
serta lapis 3 (kasus_jebakan/kasus_topik) DISALIN ke sana sebagai
test_filter_negara.py dan test_filter_topik.py — versi di sini TIDAK dihapus
dan tetap dipanggil apa adanya oleh jalankan(). Lapis 1
(bandingkan_terhadap_catatan) sengaja TIDAK dipindah: nilainya justru pada
pengujian terhadap data nyata di database, sesuatu yang pytest murni
(tanpa fixture database) tidak bisa lakukan. Kalau salah satu lapis di sini
terlihat seperti duplikat pytest, itu disengaja, bukan sisa lupa dihapus.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Berita

from .filter_negara import cocok_negara, tentukan_peran
from .filter_topik import pemicu_topik

# Negara yang kata kuncinya sudah diverifikasi pada Siklus 2. Kalau salah satu
# dari ini HILANG atau BERUBAH pemicunya setelah kata kunci baru ditambahkan,
# artinya perubahan itu merusak yang sudah terbukti — perbaiki dulu, jangan
# diteruskan.
NEGARA_TERVERIFIKASI = ("IDN", "FRA", "TUR", "KOR", "USA")

# CATATAN PENGUKURAN — kenapa TIDAK ada ambang bukti tambahan.
#
# Kata kunci 6 negara baru memunculkan 16 relasi, dan sebagian jelas cuma
# sebutan latar: "US Army requests 133,000 GMLRS rockets" memicu Rusia lewat
# kata "russia" dalam konteks perang Ukraina, bukan Rusia sebagai subjek.
# Godaan yang wajar: tuntut bukti lebih kuat sebelum sebuah negara dicatat.
#
# Tiga aturan kandidat diukur terhadap 54 relasi nyata di database, dan
# ketiganya merusak baseline yang sudah terverifikasi Siklus 2:
#
#   aturan                     relasi lama bertahan   relasi baru bertahan
#   ada kecocokan platform/entitas    15 dari 38            2 dari 16
#   kata kunci muncul di judul        12 dari 38            3 dari 16
#   minimal 2 pemicu                  24 dari 38           10 dari 16
#
# Membuang 14-26 relasi yang sudah benar demi menyingkirkan 6 yang lemah
# adalah pertukaran yang buruk. Jadi seluruh kecocokan dipertahankan, dan
# pemilahan subjek diserahkan ke tentukan_peran() yang memang sudah menimbang
# bukti — pada berita-berita itu USA tetap terpilih sebagai pelaku, dan Rusia
# tercatat sebagai 'terlibat', yang memang benar apa adanya.
#
# Diukur 20 Agustus 2026. Kalau nanti ada yang ingin memasang ambang lagi,
# ulangi pengukurannya dulu terhadap data saat itu.


def _pemicu_tersimpan(catatan: str | None) -> dict[str, set[str]]:
    """Urai kembali `catatan_filter` jadi {kode: {kata pemicu}}.

    Formatnya ditulis oleh ingest(): "filter negara memicu — IDN: a, b | FRA: c"
    """
    hasil: dict[str, set[str]] = {}
    if not catatan:
        return hasil
    isi = catatan.split("—", 1)[-1]
    for bagian in isi.split("|"):
        if ":" not in bagian:
            continue
        kode, kata = bagian.split(":", 1)
        kode = kode.strip()
        if re.fullmatch(r"[A-Z]{3}", kode):
            hasil[kode] = {k.strip() for k in kata.split(",") if k.strip()}
    return hasil


def bandingkan_terhadap_catatan(db: Session, verbose: bool = True) -> dict:
    """Jalankan filter versi sekarang atas teks berita tersimpan, lalu
    bandingkan dengan pemicu yang dibekukan saat berita itu masuk."""
    baris = list(db.scalars(select(Berita)))
    regresi: list[str] = []
    baru_per_negara: dict[str, list[tuple[str, list[str]]]] = {}

    for b in baris:
        sebelum = _pemicu_tersimpan(b.catatan_filter)
        if not sebelum:
            continue  # berita input admin tidak lewat filter negara

        sesudah = cocok_negara(b.judul, b.teks_mentah or "")

        for kode in NEGARA_TERVERIFIKASI:
            if kode not in sebelum:
                continue
            if kode not in sesudah:
                regresi.append(f"HILANG {kode} pada '{b.judul[:60]}'")
            elif set(sesudah[kode]) != sebelum[kode]:
                hilang = sebelum[kode] - set(sesudah[kode])
                if hilang:
                    regresi.append(
                        f"BERUBAH {kode} pada '{b.judul[:50]}' "
                        f"— pemicu hilang: {sorted(hilang)}"
                    )

        for kode, kata in sesudah.items():
            if kode not in sebelum:
                baru_per_negara.setdefault(kode, []).append((b.judul, kata))

    if verbose:
        print(f"Berita diperiksa: {len(baris)}")
        print(f"\nRegresi pada {len(NEGARA_TERVERIFIKASI)} negara terverifikasi: "
              f"{len(regresi)}")
        for r in regresi:
            print(f"  ! {r}")
        if not regresi:
            print("  (nol — kata kunci lama tidak terganggu)")

        total_baru = sum(len(v) for v in baru_per_negara.values())
        print(f"\nRelasi negara BARU yang muncul: {total_baru}")
        for kode in sorted(baru_per_negara, key=lambda k: -len(baru_per_negara[k])):
            daftar = baru_per_negara[kode]
            print(f"\n  {kode} — {len(daftar)} berita:")
            for judul, kata in daftar[:12]:
                print(f"     '{judul[:62]}'")
                print(f"        pemicu: {', '.join(kata[:6])}")
            if len(daftar) > 12:
                print(f"     … dan {len(daftar) - 12} lagi")

    return {
        "diperiksa": len(baris),
        "regresi": regresi,
        "baru_per_negara": {k: len(v) for k, v in baru_per_negara.items()},
    }


# Judul + teks + harapan. Ditulis dari kasus nyata yang pernah menipu filter,
# atau dari jebakan yang jelas terlihat saat kata kunci baru disusun.
JEBAKAN: list[tuple[str, str, str, dict[str, bool]]] = [
    (
        "false positive Siklus 2",
        "Thales Australia whips together armed UGV",
        "The Australian Army received the new vehicle from Thales Australia "
        "for evaluation at Puckapunyal.",
        {"FRA": False, "AUS": True},
    ),
    (
        # Catatan: artikel ini juga TIDAK memicu USA, dan itu benar apa adanya —
        # kata kunci USA memuat "us military" tapi bukan "us navy". Celah recall
        # itu nyata, tapi sengaja TIDAK ditambal di Siklus 4: USA sudah menjadi
        # pelaku pada 28 dari 34 berita, dan menambah kata kuncinya justru
        # memperparah ketimpangan yang ingin diperbaiki siklus ini.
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
        "regresi pembobotan pelaku",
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


def kasus_jebakan(verbose: bool = True) -> list[str]:
    """Jalankan kasus jebakan. Mengembalikan daftar kegagalan (kosong = lulus)."""
    gagal: list[str] = []
    for label, judul, teks, harapan in JEBAKAN:
        hasil = cocok_negara(judul, teks)
        for kode, harus_ada in harapan.items():
            ada = kode in hasil
            if ada != harus_ada:
                gagal.append(
                    f"[{label}] {kode} seharusnya "
                    f"{'ADA' if harus_ada else 'TIDAK ADA'}, "
                    f"nyatanya {'ada' if ada else 'tidak ada'} "
                    f"(pemicu: {hasil.get(kode, [])})"
                )
        if verbose:
            tanda = "ok " if not any(g.startswith(f"[{label}]") for g in gagal) else "GAGAL"
            print(f"  {tanda} {label}: {sorted(hasil)}")

    # Pelaku pada kasus Scorpène harus tetap Prancis (bug pembobotan Siklus 2).
    _, judul, teks, _ = JEBAKAN[5]
    cocokan = cocok_negara(judul, teks)
    peran = tentukan_peran(cocokan, judul)
    if peran.get("FRA") != "pelaku":
        gagal.append(
            f"[regresi pembobotan pelaku] pelaku seharusnya FRA, nyatanya {peran}"
        )
    elif verbose:
        print(f"  ok  pelaku Scorpène: FRA (peran penuh: {peran})")

    return gagal


# Kasus penjaga topik (crawler/filter_topik.py), Siklus 5.
#
# Seluruh judul di bawah diambil APA ADANYA dari feed CNN Indonesia dan Korea
# Herald saat sumbernya diuji, bukan dikarang. Empat di antaranya adalah cacat
# yang benar-benar ditemukan oleh pengukuran pertama dan memicu perbaikan kata
# kunci — dipasang di sini supaya perbaikannya tidak bisa hilang diam-diam.
JEBAKAN_TOPIK: list[tuple[str, str, bool]] = [
    # (label, judul, harus_lolos)
    ("TNI kirim kapal rumah sakit",
     "TNI AD Kirim Kapal Rumah Sakit ke NTT, TNI AL Mobilisasi 5 KRI", True),
    ("Kemhan jual KRI",
     "Kemhan Ungkap Alasan Pemerintah Akan Jual KRI Ki Hajar Dewantara", True),
    # Positif palsu yang ditemukan pengukuran: "mabes" menyalakan Mabes POLRI.
    ("Mabes Polri bukan militer",
     "Polri Tegaskan Penetapan Febrie Tersangka Usai Kantongi 2 Alat Bukti", False),
    # Negatif palsu yang ditemukan pengukuran: hanya ada "defense ministry".
    ("Menteri pertahanan Korea",
     "Defense Minister shares N. Korea nuke estimate above Trump's", True),
    ("Senjata nuklir",
     "What is behind Trump's '57 North Korean nuclear weapons' remark", True),
    # "nuklir" tanpa konteks militer harus tetap ditolak — alasan kata kuncinya
    # dibatasi frasa lengkap, bukan kata "nuclear" telanjang.
    ("Nuklir sipil (SMR)",
     "Why Gates' visit matters for Korea's SMR ambitions", False),
    ("Gempa", "Update Korban Gempa NTT: 72 Meninggal Dunia, 900 Luka-luka", False),
    ("Korupsi", "FOTO: Eks Kakanwil Pajak Haniv Ditahan KPK dalam Kasus Gratifikasi", False),
    ("Cuaca", "Pramono Perintahkan Modifikasi Cuaca Jakarta Jumat: Besok Ada Awan", False),
    ("Hiburan", "RM, J-Hope of BTS face criticism after attending Chris Brown concert", False),
    ("Gim", "Nexon launches W250b hunt for next global game IP", False),
    ("Ponsel", "Samsung to push smartphone volumes despite profit squeeze: mobile chief", False),
    # Ditemukan 21 Agustus 2026 dari antrean nyata: "military" sendirian
    # meloloskan wajib militer idola K-pop, topik reguler media Korea.
    ("Wajib militer idola K-pop",
     "Seventeen's Vernon releases farewell single ahead of military enlistment", False),
]


def kasus_topik(verbose: bool = True) -> list[str]:
    """Jalankan kasus penjaga topik. Kosong = lulus."""
    gagal: list[str] = []
    for label, judul, harus_lolos in JEBAKAN_TOPIK:
        pemicu = pemicu_topik(judul)
        lolos = bool(pemicu)
        if lolos != harus_lolos:
            gagal.append(
                f"[{label}] seharusnya {'LOLOS' if harus_lolos else 'DITOLAK'}, "
                f"nyatanya {'lolos' if lolos else 'ditolak'} (pemicu: {pemicu})"
            )
        if verbose:
            print(f"  {'ok ' if lolos == harus_lolos else 'GAGAL'} {label}: {pemicu}")
    return gagal


def jalankan(db: Session) -> int:
    """Seluruh verifikasi. Mengembalikan kode keluar (0 = lulus)."""
    print("=" * 62)
    print("LAPIS 1 — regresi terhadap berita tersimpan")
    print("=" * 62)
    hasil = bandingkan_terhadap_catatan(db)

    print("\n" + "=" * 62)
    print("LAPIS 2 — kasus jebakan filter negara")
    print("=" * 62)
    gagal = kasus_jebakan()

    print("\n" + "=" * 62)
    print("LAPIS 3 — kasus penjaga topik")
    print("=" * 62)
    gagal_topik = kasus_topik()

    print("\n" + "=" * 62)
    if hasil["regresi"] or gagal or gagal_topik:
        print("HASIL: TIDAK LULUS")
        for g in gagal + gagal_topik:
            print(f"  ! {g}")
        return 1
    print(
        "HASIL: LULUS — kata kunci lama utuh, jebakan negara dan topik "
        "seluruhnya tertangkap"
    )
    return 0
