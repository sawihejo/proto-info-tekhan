"""Uji crawler/fetcher_artikel.py — fungsi murni saja, tanpa jaringan.

`kuota_wajar()` normalnya memanggil `_robots()` yang mengambil robots.txt
lewat jaringan. Di sini cache `_cache_robots` diisi manual SEBELUM memanggil,
supaya `_robots()` menemukan cache dan tidak pernah menyentuh jaringan —
lihat baris pertama `_robots()`: `if host in _cache_robots: return ...`.
"""

from __future__ import annotations

from crawler import fetcher_artikel as fa


class _RobotPalsu:
    """Pengganti RobotFileParser untuk menguji kuota_wajar() tanpa jaringan."""

    def __init__(self, delay: float | None):
        self._delay = delay

    def crawl_delay(self, _agen: str) -> float | None:
        return self._delay


class TestAlasanDitolak:
    def test_domain_diizinkan_mengembalikan_none(self):
        assert fa.alasan_ditolak("https://breakingdefense.com/artikel") is None

    def test_domain_ditolak_mengembalikan_alasan_tercatat(self):
        alasan = fa.alasan_ditolak("https://www.janes.com/artikel")
        assert alasan is not None
        assert "Disallow" in alasan

    def test_domain_tak_dikenal_ditolak_dengan_alasan_generik(self):
        alasan = fa.alasan_ditolak("https://situs-acak-tak-diverifikasi.example/x")
        assert alasan == "domain belum diverifikasi robots.txt/ToS oleh manusia"


class TestKuotaWajar:
    def test_jeda_normal_memberi_kuota_besar(self):
        """Tanpa robots.txt yang membatasi (rp=None), jeda_untuk() jatuh ke
        JEDA_ANTAR_REQUEST=3.0 detik. Anggaran 180 detik -> 180//3 + 1 = 61."""
        host = "contoh-jeda-normal.test"
        fa._cache_robots[host] = None
        try:
            kuota = fa.kuota_wajar(f"https://{host}/artikel")
            assert kuota == 61
        finally:
            del fa._cache_robots[host]

    def test_crawl_delay_ekstrem_membatasi_kuota_ke_minimum(self):
        """Analog kasus nyata: satu host meminta jeda sangat panjang. Kuota
        harus turun ke 1, BUKAN mengabaikan jedanya (lihat docstring
        ANGGARAN_WAKTU_PER_SUMBER di fetcher_artikel.py)."""
        host = "contoh-jeda-ekstrem.test"
        fa._cache_robots[host] = _RobotPalsu(delay=600.0)
        try:
            kuota = fa.kuota_wajar(f"https://{host}/artikel")
            assert kuota == 1
        finally:
            del fa._cache_robots[host]

    def test_kuota_minimal_selalu_satu(self):
        """Bahkan jeda yang sangat ekstrem tidak boleh membuat kuota nol —
        sumber tetap maju satu artikel per run, bukan berhenti total."""
        host = "contoh-jeda-sangat-ekstrem.test"
        fa._cache_robots[host] = _RobotPalsu(delay=100000.0)
        try:
            kuota = fa.kuota_wajar(f"https://{host}/artikel")
            assert kuota == 1
        finally:
            del fa._cache_robots[host]


class TestPengurasArtikel:
    def _urai(self, html: str) -> str:
        p = fa._PengurasArtikel()
        p.feed(html)
        return p.rakit()

    def test_hanya_paragraf_dalam_article_dipakai_bila_ada(self):
        html = (
            "<nav><p>Menu navigasi yang cukup panjang untuk lolos ambang.</p></nav>"
            "<article><p>Ini paragraf isi artikel yang sungguh-sungguh panjang.</p></article>"
        )
        hasil = self._urai(html)
        assert "Ini paragraf isi artikel" in hasil
        assert "Menu navigasi" not in hasil

    def test_tanpa_tag_article_seluruh_paragraf_dipakai(self):
        html = (
            "<div><p>Paragraf pertama yang cukup panjang untuk lolos ambang.</p>"
            "<p>Paragraf kedua yang juga cukup panjang untuk lolos ambang.</p></div>"
        )
        hasil = self._urai(html)
        assert "Paragraf pertama" in hasil
        assert "Paragraf kedua" in hasil

    def test_paragraf_terlalu_pendek_dibuang(self):
        html = "<article><p>Pendek.</p></article>"
        assert self._urai(html) == ""
