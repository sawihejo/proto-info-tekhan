"""Uji crawler/fetcher_rss.py — fungsi murni saja, tanpa jaringan.

Regresi wajib: `_bahasa_aman()`. Bug nyata Siklus 5 — feed Korea Herald
mengisi tag <language> dengan "The korea Herald" (nama medianya sendiri),
bukan kode ISO. Kolom `berita.bahasa` dibatasi VARCHAR(10), dan nilai itu
membatalkan SELURUH transaksi ingest, bukan cuma satu baris. Test ini
mengunci perbaikannya supaya tidak bisa kembali diam-diam.
"""

from __future__ import annotations

from types import SimpleNamespace

from crawler.fetcher_rss import _ambil_tanggal, _bahasa_aman, bersihkan_html


class TestBahasaAman:
    def test_nilai_sampah_dari_nama_media_ditolak(self):
        """Kasus nyata yang menghentikan pipeline pada 21 Agustus 2026."""
        assert _bahasa_aman("The korea Herald") is None

    def test_kode_dengan_wilayah_dipotong(self):
        assert _bahasa_aman("en-US") == "en"

    def test_kode_dua_huruf_tetap_apa_adanya(self):
        assert _bahasa_aman("id") == "id"

    def test_kode_tiga_huruf_diterima(self):
        assert _bahasa_aman("ind") == "ind"

    def test_none_tetap_none(self):
        assert _bahasa_aman(None) is None

    def test_string_kosong_jadi_none(self):
        assert _bahasa_aman("") is None

    def test_angka_atau_frasa_acak_ditolak(self):
        assert _bahasa_aman("Bahasa Indonesia") is None
        assert _bahasa_aman("123") is None


class TestAmbilTanggal:
    def test_published_parsed_dipakai_lebih_dulu(self):
        entri = SimpleNamespace(
            published_parsed=(2026, 8, 21, 10, 0, 0, 0, 0, 0),
            updated_parsed=(2026, 8, 20, 10, 0, 0, 0, 0, 0),
        )
        assert _ambil_tanggal(entri).isoformat() == "2026-08-21"

    def test_fallback_ke_updated_parsed(self):
        entri = SimpleNamespace(updated_parsed=(2026, 8, 20, 10, 0, 0, 0, 0, 0))
        assert _ambil_tanggal(entri).isoformat() == "2026-08-20"

    def test_tanpa_tanggal_mengembalikan_none(self):
        entri = SimpleNamespace()
        assert _ambil_tanggal(entri) is None


class TestBersihkanHtml:
    def test_tag_dibuang_teks_tersisa(self):
        html = "<p>Berita <b>penting</b> hari ini.</p>"
        assert bersihkan_html(html) == "Berita penting hari ini."

    def test_script_dan_style_ikut_dibuang(self):
        html = "<script>alert(1)</script><p>Isi asli</p><style>.x{}</style>"
        assert bersihkan_html(html) == "Isi asli"

    def test_beberapa_paragraf_jadi_baris_terpisah(self):
        html = "<p>Paragraf satu.</p><p>Paragraf dua.</p>"
        hasil = bersihkan_html(html)
        assert "Paragraf satu." in hasil
        assert "Paragraf dua." in hasil
