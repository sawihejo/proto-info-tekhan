"""Uji AI/summarizer/schema.py — validasi Pydantic murni, tanpa memanggil model.

Regresi wajib: normalisasi `confidence_score`. Bug nyata Siklus 5 — qwen3:4b
sesekali mengembalikan skala 0-100 walau prompt eksplisit meminta 0.0-1.0.
Kolom database punya CHECK 0.0-1.0, dan pelanggarannya pernah menghentikan
batch AI di tengah jalan (24 artikel belum sempat diproses). Test ini
mengunci jaring pengamannya.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from summarizer.schema import HasilKlasifikasi


def _buat(confidence_score: float) -> HasilKlasifikasi:
    return HasilKlasifikasi(
        relevan=True,
        klasifikasi_operasi="udara",
        bentuk="lainnya",
        confidence_score=confidence_score,
        alasan_singkat="tes",
    )


class TestNormalisasiConfidence:
    def test_skala_0_100_dikonversi_ke_pecahan(self):
        """Kasus nyata yang menghentikan batch AI kedua Siklus 5."""
        assert _buat(90).confidence_score == pytest.approx(0.9)

    def test_nilai_pecahan_yang_sudah_benar_tidak_berubah(self):
        assert _buat(0.85).confidence_score == pytest.approx(0.85)

    def test_nilai_ekstrem_di_atas_100_tetap_dijepit_ke_satu(self):
        """Jaring pengaman untuk kasus yang bahkan bukan skala persen."""
        assert _buat(150).confidence_score == pytest.approx(1.0)

    def test_nol_tetap_nol(self):
        assert _buat(0.0).confidence_score == pytest.approx(0.0)

    def test_batas_bawah_tidak_pernah_negatif(self):
        assert _buat(-5).confidence_score == pytest.approx(0.0)


class TestNilaiDiLuarDaftar:
    def test_klasifikasi_operasi_di_luar_enam_kategori_ditolak(self):
        """Enam kategori: darat/laut/udara (matra) + siber/lintas-matra/
        kebijakan-umum (kategori tambahan, bukan matra). "antariksa" bukan
        salah satunya (brief bagian 2: matra ini dikeluarkan)."""
        with pytest.raises(ValidationError):
            HasilKlasifikasi(
                relevan=True,
                klasifikasi_operasi="antariksa",
                bentuk="lainnya",
                confidence_score=0.9,
                alasan_singkat="tes",
            )

    def test_bentuk_di_luar_lima_kategori_ditolak(self):
        with pytest.raises(ValidationError):
            HasilKlasifikasi(
                relevan=True,
                klasifikasi_operasi="udara",
                bentuk="kategori-yang-tidak-ada",
                confidence_score=0.9,
                alasan_singkat="tes",
            )
