"""Uji crawler/dedup.py — hash(judul dinormalisasi + tanggal)."""

from __future__ import annotations

from datetime import date

from crawler.dedup import hash_dedup


def test_input_sama_menghasilkan_hash_sama():
    a = hash_dedup("Judul Berita", date(2026, 8, 21))
    b = hash_dedup("Judul Berita", date(2026, 8, 21))
    assert a == b


def test_beda_spasi_dan_tanda_baca_dianggap_sama():
    a = hash_dedup("Judul  Berita!!", date(2026, 8, 21))
    b = hash_dedup("judul berita", date(2026, 8, 21))
    assert a == b


def test_judul_berbeda_menghasilkan_hash_berbeda():
    a = hash_dedup("Judul Satu", date(2026, 8, 21))
    b = hash_dedup("Judul Dua", date(2026, 8, 21))
    assert a != b


def test_tanggal_berbeda_menghasilkan_hash_berbeda():
    a = hash_dedup("Judul Sama", date(2026, 8, 21))
    b = hash_dedup("Judul Sama", date(2026, 8, 22))
    assert a != b


def test_tanpa_tanggal_tetap_sah_dan_konsisten():
    a = hash_dedup("Judul Tanpa Tanggal", None)
    b = hash_dedup("Judul Tanpa Tanggal", None)
    assert a == b
