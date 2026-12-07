"""Batch runner untuk checkpoint evaluasi Siklus 1.

Memproses semua artikel di data/input/ (kecuali yang fiktif, ditandai nama
file diawali "contoh-"), simpan hasil JSON, catat token usage, dan siapkan
baris di lembar skor (data/eval/hasil_evaluasi.csv) supaya tinggal diisi
manual berdasarkan rubrik di data/eval/rubrik.md.

Kolom metadata (url_asli, nama_media, tanggal_akses, matra_manual) yang
sudah pernah diisi TIDAK ditimpa saat dijalankan ulang — kolom itu properti
artikelnya, bukan properti hasil AI. Kolom skor (akurasi_fakta, dst) SELALU
dikosongkan ulang, karena kalau kamu menjalankan ini lagi setelah mengubah
prompt, skor lama sudah tidak relevan untuk output yang baru.

Jalankan:
    python evaluasi.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from summarizer import analisis, buat_client, config
from summarizer.usage import PelacakUsage

EVAL_DIR = config.DATA_DIR / "eval"
LEMBAR_SKOR = EVAL_DIR / "hasil_evaluasi.csv"
LOG_USAGE = EVAL_DIR / "usage_log.csv"

# Kolom metadata: milik artikel, dipertahankan lintas run.
KOLOM_METADATA = ["url_asli", "nama_media", "tanggal_akses", "matra_manual"]

# Kolom skor: milik hasil AI pada run ini, selalu dikosongkan ulang.
KOLOM_SKOR = [
    "akurasi_fakta",
    "kelengkapan",
    "kejelasan_signifikansi",
    "atribusi_terjaga",
    "catatan",
]

KOLOM_LEMBAR_SKOR = (
    ["file", "judul", "dihasilkan_pada", "model_versi"]
    + KOLOM_METADATA
    + ["klasifikasi_operasi_ai", "confidence"]
    + KOLOM_SKOR
)


def artikel_uji() -> list[Path]:
    """Semua .txt di data/input/, kecuali yang ditandai fiktif (prefix 'contoh-')."""
    return sorted(
        p for p in config.INPUT_DIR.glob("*.txt") if not p.stem.startswith("contoh-")
    )


def baca_artikel(path: Path) -> tuple[str, str]:
    baris = path.read_text(encoding="utf-8").strip().splitlines()
    judul = baris[0].strip()
    teks = "\n".join(baris[1:]).strip()
    return judul, teks


def muat_metadata_lama(path: Path) -> dict[str, dict[str, str]]:
    """Baca lembar skor lama, ambil kolom metadata saja (bukan skor)."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return {
            row["file"]: {k: row.get(k, "") for k in KOLOM_METADATA}
            for row in csv.DictReader(f)
        }


def main() -> int:
    config.ensure_dirs()
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    file_list = artikel_uji()
    if not file_list:
        print(
            "Tidak ada artikel asli di data/input/ (selain contoh fiktif).\n"
            "Simpan artikel sebagai .txt di sana dulu — baris pertama judul, "
            "sisanya isi berita.",
            file=sys.stderr,
        )
        return 1

    client = buat_client()
    pelacak = PelacakUsage()
    metadata_lama = muat_metadata_lama(LEMBAR_SKOR)
    baris_baru: list[dict[str, str]] = []

    for path in file_list:
        judul, teks = baca_artikel(path)
        print(f"Memproses: {path.name} — {judul}", file=sys.stderr)

        hasil = analisis(
            judul=judul,
            teks=teks,
            client=client,
            pelacak=pelacak,
            file_artikel=path.name,
        )

        output_path = config.OUTPUT_DIR / f"{path.stem}.json"
        output_path.write_text(hasil.model_dump_json(indent=2), encoding="utf-8")

        metadata = metadata_lama.get(path.name, {k: "" for k in KOLOM_METADATA})
        baris = {
            "file": path.name,
            "judul": judul,
            "dihasilkan_pada": hasil.dihasilkan_pada,
            # Wajib tercatat: skor rubrik hanya bermakna kalau diketahui model
            # mana yang menghasilkannya. Model bisa berganti antar-run (mis.
            # saat kuota satu model habis dan kita turun ke model lain).
            "model_versi": hasil.model_versi,
            **metadata,
            "klasifikasi_operasi_ai": hasil.klasifikasi_operasi,
            "confidence": hasil.confidence_score,
            **{k: "" for k in KOLOM_SKOR},
        }
        baris_baru.append(baris)

    with LEMBAR_SKOR.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=KOLOM_LEMBAR_SKOR)
        writer.writeheader()
        writer.writerows(baris_baru)

    pelacak.simpan_csv(LOG_USAGE)

    print(f"\n{len(file_list)} artikel diproses.", file=sys.stderr)
    print(f"Hasil JSON  : {config.OUTPUT_DIR}", file=sys.stderr)
    print(f"Lembar skor : {LEMBAR_SKOR}", file=sys.stderr)
    print(
        "  -> isi kolom url_asli/nama_media/tanggal_akses/matra_manual (sekali saja,"
        " dipertahankan lintas run) dan kolom skor sesuai data/eval/rubrik.md",
        file=sys.stderr,
    )
    print(f"Log usage   : {LOG_USAGE}  (total {pelacak.total_keseluruhan()} token)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
