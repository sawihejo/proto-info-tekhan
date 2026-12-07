"""Uji fungsi murni untuk panel monitoring mingguan.

Sama seperti test_schema_ai.py: hanya fungsi murni (tanggal, format teks,
validasi Pydantic) — tanpa database, mengikuti batasan conftest.py.
"""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from crawler.laporan_mingguan import minggu_lalu
from summarizer.laporan_mingguan import (
    _format_ringkasan,
    _format_ringkasan_matra,
    _format_top_alutsista,
)
from summarizer.schema import HasilLaporanMingguan
from summarizer.validasi import periksa_laporan_mingguan

# Sintesis wajar: paragraf mengalir, menyimpulkan pola, tanpa daftar bernomor.
_SINTESIS_WAJAR = (
    "Minggu ini didominasi Amerika Serikat dengan 52 dari 95 berita, terutama "
    "pengadaan sistem pertahanan udara untuk Qatar. Pola yang menonjol adalah "
    "percepatan transfer sistem penangkal rudal ke kawasan Teluk, sementara "
    "India dan Jepang bergerak lewat kerja sama pembangunan kapal bersama."
)


def _laporan(ringkasan: str, saran: list[str] | None = None) -> HasilLaporanMingguan:
    return HasilLaporanMingguan(ringkasan=ringkasan, saran=saran or [])


class TestMingguLalu:
    def test_dari_hari_senin_mengembalikan_minggu_kalender_sebelumnya(self):
        """Job dijalankan Senin pagi — harus merangkum minggu yang BARU
        SELESAI, bukan minggu berjalan yang datanya belum lengkap."""
        mulai, selesai = minggu_lalu(date(2026, 8, 24))  # Senin
        assert mulai == date(2026, 8, 17)
        assert selesai == date(2026, 8, 23)

    def test_dari_tengah_minggu_tetap_mengambil_minggu_kalender_sebelumnya(self):
        """Job manual (CLI) dijalankan hari apa pun tetap konsisten — bukan
        "7 hari ke belakang dari hari ini", tapi Senin-Minggu kalender."""
        mulai, selesai = minggu_lalu(date(2026, 8, 20))  # Kamis
        assert mulai == date(2026, 8, 10)
        assert selesai == date(2026, 8, 16)

    def test_rentang_selalu_tujuh_hari(self):
        mulai, selesai = minggu_lalu(date(2026, 1, 5))
        assert (selesai - mulai).days == 6


class TestFormatBahan:
    def test_top_alutsista_kosong_diberi_keterangan(self):
        assert "tidak ada" in _format_top_alutsista([]).lower()

    def test_top_alutsista_terisi_menyertakan_nama_dan_jumlah(self):
        teks = _format_top_alutsista([("F-16", 5), ("Rafale", 2)])
        assert "F-16: 5 berita" in teks
        assert "Rafale: 2 berita" in teks

    def test_ringkasan_kosong_diberi_keterangan(self):
        assert "tidak ada" in _format_ringkasan([]).lower()

    def test_ringkasan_terisi_diberi_nomor_urut(self):
        teks = _format_ringkasan(["Berita pertama.", "Berita kedua."])
        assert "1. Berita pertama." in teks
        assert "2. Berita kedua." in teks


class TestFormatRingkasanMatra:
    """Bahan prompt roll-up (Tugas per-matra, 31 Agustus 2026): daftar
    (matra, hasil) yang sudah disintesis per matra, BUKAN dict — urutan
    matra adalah pengetahuan backend (MATRA_VALID), modul AI ini sengaja
    tidak mengimpor apa pun dari backend/."""

    def test_kosong_diberi_keterangan(self):
        assert "tidak ada" in _format_ringkasan_matra([]).lower()

    def test_terisi_menyertakan_label_matra_dan_ringkasannya(self):
        hasil_udara = HasilLaporanMingguan(ringkasan="Tren udara menonjol.", saran=[])
        hasil_laut = HasilLaporanMingguan(ringkasan="Tren laut stabil.", saran=[])
        teks = _format_ringkasan_matra([("udara", hasil_udara), ("laut", hasil_laut)])
        assert "=== udara ===" in teks
        assert "Tren udara menonjol." in teks
        assert "=== laut ===" in teks
        assert "Tren laut stabil." in teks
        # Urutan mengikuti urutan daftar yang diberikan, bukan diurutkan ulang.
        assert teks.index("udara") < teks.index("laut")


class TestHasilLaporanMingguan:
    def test_saran_boleh_kosong(self):
        hasil = HasilLaporanMingguan(ringkasan="Tidak ada pola menonjol.", saran=[])
        assert hasil.saran == []

    def test_field_wajib_ada(self):
        with pytest.raises(ValidationError):
            HasilLaporanMingguan(saran=["x"])  # ringkasan hilang

    def test_em_dash_di_ringkasan_diganti_koma(self):
        """Prompt sudah melarang em dash, tapi model tidak selalu patuh."""
        hasil = HasilLaporanMingguan(ringkasan="Pola A — juga pola B.", saran=[])
        assert "—" not in hasil.ringkasan
        assert hasil.ringkasan == "Pola A, juga pola B."

    def test_em_dash_di_saran_diganti_koma(self):
        hasil = HasilLaporanMingguan(ringkasan="x", saran=["Pantau X — dan Y."])
        assert "—" not in hasil.saran[0]


class TestPeriksaLaporanMingguan:
    """Regresi untuk kegagalan NYATA pada laporan mingguan pertama.

    Model tidak menyintesis pola; ia mendeskripsikan bahan yang diberikan lalu
    mendaftar ulang tiap berita. Bentuk Pydantic-nya sah dan panjangnya lolos
    ambang mana pun yang dipakai tahap lain, jadi hanya pemeriksaan khusus
    inilah yang menangkapnya.
    """

    def test_sintesis_wajar_lolos(self):
        assert periksa_laporan_mingguan(_laporan(_SINTESIS_WAJAR)) is None

    def test_mendeskripsikan_bahan_ditolak(self):
        """Pembukaan persis dari laporan pertama yang gagal."""
        alasan = periksa_laporan_mingguan(
            _laporan(
                "Konten yang Anda berikan terdiri dari 30 poin berita terkait "
                "pertahanan. Berikut ringkasan singkat dari tiap poin: isi."
            )
        )
        assert alasan is not None
        assert "mendeskripsikan bahan" in alasan

    def test_daftar_bernomor_ditolak(self):
        alasan = periksa_laporan_mingguan(
            _laporan(
                "Rangkuman minggu ini.\n"
                "1. India dan Jepang menandatangani MoA keamanan laut.\n"
                "2. Ekspor BrahMos dibahas di BRICS Summit.\n"
                "3. Qatar membeli empat KC-46A senilai 4,5 miliar dolar.\n"
            )
        )
        assert alasan is not None
        assert "daftar bernomor" in alasan

    def test_dua_butir_bernomor_masih_lolos(self):
        """Ambangnya 3, supaya angka yang wajar di tengah kalimat tidak kena."""
        assert (
            periksa_laporan_mingguan(
                _laporan(f"{_SINTESIS_WAJAR}\n1. Poin pertama.\n2. Poin kedua.")
            )
            is None
        )

    def test_penanda_markdown_ditolak(self):
        """Panel merender teks polos, jadi ** tampil sebagai bintang."""
        alasan = periksa_laporan_mingguan(
            _laporan(_SINTESIS_WAJAR + " Sorotan: **Kerja Sama Militer**.")
        )
        assert alasan is not None
        assert "markdown" in alasan

    def test_terlalu_panjang_ditolak(self):
        alasan = periksa_laporan_mingguan(_laporan("Pola pertahanan kawasan. " * 200))
        assert alasan is not None
        assert "terlalu panjang" in alasan

    def test_kosong_ditolak(self):
        assert periksa_laporan_mingguan(_laporan("   ")) is not None
