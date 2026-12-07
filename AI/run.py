"""CLI: jalankan pipeline untuk satu artikel, simpan hasilnya sebagai JSON.

Format file input (.txt):
    baris pertama  -> judul berita
    baris berikutnya -> isi berita

Contoh pemakaian:
    python run.py data/input/contoh-berita.txt
    python run.py data/input/contoh-berita.txt --output data/output/uji-1.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from summarizer import analisis
from summarizer import config


def baca_artikel(path: Path) -> tuple[str, str]:
    """Pisahkan judul (baris pertama non-kosong) dari isi berita."""
    isi = path.read_text(encoding="utf-8").strip()
    if not isi:
        raise ValueError(f"File kosong: {path}")

    baris = isi.splitlines()
    judul = baris[0].strip()
    teks = "\n".join(baris[1:]).strip()

    if not teks:
        raise ValueError(
            f"{path} hanya berisi satu baris. Baris pertama dipakai sebagai judul, "
            "jadi isi beritanya harus ditulis di baris berikutnya."
        )
    return judul, teks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Path file .txt berisi artikel")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Path file JSON hasil (default: data/output/<nama-input>.json)",
    )
    args = parser.parse_args()

    config.ensure_dirs()

    judul, teks = baca_artikel(args.input)
    output_path = args.output or config.OUTPUT_DIR / f"{args.input.stem}.json"

    print(f"Memproses: {judul}", file=sys.stderr)
    hasil = analisis(judul=judul, teks=teks)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        hasil.model_dump_json(indent=2), encoding="utf-8"
    )

    print(f"\nKlasifikasi: {hasil.klasifikasi_operasi} "
          f"(confidence {hasil.confidence_score})", file=sys.stderr)
    print(f"Entitas    : {', '.join(hasil.entitas_alutsista) or '-'}", file=sys.stderr)
    print(f"Tersimpan  : {output_path}", file=sys.stderr)
    print(f"\n--- Ringkasan inti ---\n{hasil.ringkasan_inti}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
