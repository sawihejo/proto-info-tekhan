"""Pencatat token usage tiap panggilan API.

Dipakai untuk membangun data biaya riil (bukan estimasi) — akan berguna
saat mengajukan pendanaan tier berbayar (lihat diskusi di README.md).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from .penyedia import Balasan


@dataclass
class CatatanUsage:
    file_artikel: str
    tahap: str
    model: str
    input_tokens: int
    output_tokens: int
    total_tokens: int


@dataclass
class PelacakUsage:
    """Kumpulkan usage dari beberapa panggilan API dalam satu sesi/run."""

    catatan: list[CatatanUsage] = field(default_factory=list)

    def catat(
        self, file_artikel: str, tahap: str, model: str, balasan: Balasan
    ) -> None:
        """Catat pemakaian satu panggilan.

        Menerima `Balasan` (sudah dinormalkan di penyedia.py), bukan objek usage
        mentah milik SDK — nama field-nya berbeda tiap penyedia, dan penormalan
        itu bukan urusan modul pencatatan.
        """
        self.catatan.append(
            CatatanUsage(
                file_artikel=file_artikel,
                tahap=tahap,
                model=model,
                input_tokens=balasan.input_tokens,
                output_tokens=balasan.output_tokens,
                total_tokens=balasan.total_tokens,
            )
        )

    def total_per_artikel(self, file_artikel: str) -> int:
        return sum(c.total_tokens for c in self.catatan if c.file_artikel == file_artikel)

    def total_keseluruhan(self) -> int:
        return sum(c.total_tokens for c in self.catatan)

    def simpan_csv(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                ["file_artikel", "tahap", "model", "input_tokens", "output_tokens", "total_tokens"]
            )
            for c in self.catatan:
                writer.writerow(
                    [c.file_artikel, c.tahap, c.model, c.input_tokens, c.output_tokens, c.total_tokens]
                )
