"""Review manual kata kunci 6 negara baru (RUS, IND, QAT, ITA, CHN, AUS).

Kata kunci keenam negara ini sudah lolos regresi otomatis sejak Siklus 4
(lihat crawler/uji_filter.py), tapi presisinya terhadap data nyata belum
pernah diperiksa MANUSIA. Regresi otomatis hanya membuktikan "kata kunci
tidak berubah/tidak rusak" — bukan "kata kunci ini benar".

Pola modul ini MENGIKUTI AI/evaluasi.py: menghasilkan lembar CSV berisi
kolom metadata terisi otomatis, dan kolom penilaian KOSONG untuk diisi
manusia. Bedanya dengan AI/evaluasi.py: modul itu menimpa kolom skor setiap
kali dijalankan (aman untuk kasusnya, karena hanya 5 artikel dan Bekasnya
memang untuk diulang). Di sini SENGAJA TIDAK — kalau berkas review sudah
ada, ditolak menulis ulang, supaya penilaian manusia yang sudah diisi tidak
pernah hilang tanpa sengaja.

Ambang terima: >=80% benar per negara (setara 8 dari 10), sesuai keputusan
pengguna. Kalau sebuah negara di bawah ambang, kata pemicu yang paling
sering salah dilaporkan — TAPI kata kunci di filter_negara.py tidak boleh
diubah otomatis dari sini. Siklus 4 sudah membuktikan mengubah kata kunci
tanpa pengukuran merusak relasi yang sudah benar (lihat tabel pengukuran di
uji_filter.py); perubahan apa pun harus lewat keputusan manusia.
"""

from __future__ import annotations

import csv
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Berita, BeritaNegara, Negara

from .filter_negara import cocok_negara
from .uji_filter import _pemicu_tersimpan

# Negara yang direview — kata kuncinya ditambahkan Siklus 4, belum pernah
# diperiksa manusia terhadap data nyata (beda dengan 5 negara pilot Siklus 2
# yang sudah direview: IDN, FRA, TUR, KOR, USA).
NEGARA_DIREVIEW = ("RUS", "IND", "QAT", "ITA", "CHN", "AUS")

# Ambang terima presisi per negara, disepakati pengguna 21 Agustus 2026.
AMBANG_PRESISI = 0.80

MAKS_SAMPEL_PER_NEGARA = 10

KOLOM = ["kode_negara", "berita_id", "judul", "peran", "pemicu", "url", "benar", "catatan"]


def _kumpulkan_sampel(db: Session) -> list[dict]:
    """Ambil sampai MAKS_SAMPEL_PER_NEGARA relasi per negara direview.

    Hanya berita asal crawler yang diambil — berita input admin melewati
    filter kata kunci sama sekali (lihat catatan di uji_filter.py), jadi
    tidak ada apa pun untuk direview presisinya di sana. Kedua peran
    (pelaku DAN terlibat) disertakan: yang sedang dinilai adalah ketepatan
    pencocokan kata kunci, dan itu berlaku untuk kedua peran.
    """
    peta_negara_id = {
        kode: nid
        for kode, nid in db.execute(
            select(Negara.kode_iso, Negara.id).where(Negara.kode_iso.in_(NEGARA_DIREVIEW))
        )
    }

    sampel: list[dict] = []
    for kode in NEGARA_DIREVIEW:
        negara_id = peta_negara_id.get(kode)
        if negara_id is None:
            continue

        baris = db.execute(
            select(
                Berita.id, Berita.judul, Berita.url,
                Berita.catatan_filter, Berita.teks_mentah, BeritaNegara.role,
            )
            .select_from(BeritaNegara)
            .join(Berita, Berita.id == BeritaNegara.berita_id)
            .where(
                BeritaNegara.negara_id == negara_id,
                Berita.asal_input == "crawler",
            )
            .order_by(Berita.id)
            .limit(MAKS_SAMPEL_PER_NEGARA)
        ).all()

        for berita_id, judul, url, catatan_filter, teks_mentah, peran in baris:
            pemicu_per_negara = _pemicu_tersimpan(catatan_filter)
            pemicu = sorted(pemicu_per_negara.get(kode, set()))
            if not pemicu:
                # catatan_filter kosong atau format lama (pra-Siklus 4, atau
                # relasi ditambahkan sinkron_relasi_negara() yang sengaja
                # tidak menulis ulang catatan_filter beku). Hitung ulang
                # langsung dari teks_mentah supaya reviewer tetap tahu kata
                # apa yang memicu kecocokan — tanpa ini kolom pemicu kosong
                # dan manusia tidak bisa menilai apa pun.
                cocokan_ulang = cocok_negara(judul, teks_mentah or "")
                pemicu = sorted(cocokan_ulang.get(kode, []))
            sampel.append(
                {
                    "kode_negara": kode,
                    "berita_id": berita_id,
                    "judul": judul,
                    "peran": peran,
                    "pemicu": ", ".join(pemicu),
                    "url": url,
                    "benar": "",
                    "catatan": "",
                }
            )

    return sampel


def buat_lembar_review(db: Session, tujuan: Path, verbose: bool = True) -> dict[str, int]:
    """Tulis lembar CSV untuk diisi manusia. Menolak menimpa berkas yang ada.

    Mengembalikan {kode_negara: jumlah_sampel} — dipakai memberi tahu
    negara mana yang sampelnya kurang dari MAKS_SAMPEL_PER_NEGARA (data
    belum cukup, bukan kesalahan).
    """
    if tujuan.exists():
        raise FileExistsError(
            f"{tujuan} sudah ada — TIDAK ditimpa supaya penilaian manusia yang "
            "sudah diisi tidak hilang. Gunakan nama/path lain, atau hapus "
            "manual dulu kalau memang belum ada isinya."
        )

    sampel = _kumpulkan_sampel(db)
    tujuan.parent.mkdir(parents=True, exist_ok=True)

    with tujuan.open("w", newline="", encoding="utf-8") as f:
        penulis = csv.DictWriter(f, fieldnames=KOLOM)
        penulis.writeheader()
        penulis.writerows(sampel)

    jumlah: dict[str, int] = {}
    for baris in sampel:
        jumlah[baris["kode_negara"]] = jumlah.get(baris["kode_negara"], 0) + 1

    if verbose:
        print(f"Lembar review ditulis: {tujuan}")
        print(f"Total sampel: {len(sampel)}\n")
        for kode in NEGARA_DIREVIEW:
            n = jumlah.get(kode, 0)
            tanda = "" if n >= MAKS_SAMPEL_PER_NEGARA else "  (kurang dari target 10 — dicatat apa adanya, tidak dipaksakan)"
            print(f"  {kode}: {n} sampel{tanda}")

    return jumlah


def hitung_presisi(sumber: Path, verbose: bool = True) -> dict[str, dict]:
    """Baca lembar terisi, laporkan presisi per negara dan pemicu yang
    paling sering salah pada negara di bawah ambang."""
    with sumber.open("r", newline="", encoding="utf-8") as f:
        baris = list(csv.DictReader(f))

    per_negara: dict[str, dict] = {}
    for b in baris:
        kode = b["kode_negara"]
        jawaban = (b.get("benar") or "").strip().upper()
        if jawaban not in ("Y", "N"):
            continue  # belum dinilai, dilewati dari perhitungan
        d = per_negara.setdefault(kode, {"benar": 0, "total": 0, "pemicu_salah": {}})
        d["total"] += 1
        if jawaban == "Y":
            d["benar"] += 1
        else:
            for kata in (b.get("pemicu") or "").split(","):
                kata = kata.strip()
                if kata:
                    d["pemicu_salah"][kata] = d["pemicu_salah"].get(kata, 0) + 1

    if verbose:
        print(f"Presisi kata kunci per negara (ambang {AMBANG_PRESISI:.0%})")
        print("=" * 60)
        for kode in NEGARA_DIREVIEW:
            d = per_negara.get(kode)
            if not d or d["total"] == 0:
                print(f"  {kode}: belum ada baris dinilai (kolom 'benar' kosong)")
                continue
            presisi = d["benar"] / d["total"]
            lulus = presisi >= AMBANG_PRESISI
            print(
                f"  {kode}: {d['benar']}/{d['total']} = {presisi:.0%} "
                f"{'LULUS' if lulus else 'DI BAWAH AMBANG'}"
            )
            if not lulus and d["pemicu_salah"]:
                print("    kata pemicu paling sering salah:")
                for kata, n in sorted(d["pemicu_salah"].items(), key=lambda x: -x[1]):
                    print(f"      '{kata}': {n}x")
                print(
                    "    (kata kunci TIDAK diubah otomatis — putuskan dulu "
                    "bersama pengguna sebelum menyentuh filter_negara.py)"
                )
    return per_negara
