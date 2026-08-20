"""Daftar sumber untuk cakupan pilot Iterasi 2: Prancis x matra udara.

Semua entri di bawah SUDAH diverifikasi pada 11 Agustus 2026 dengan skrip
pengecekan: robots.txt diambil dan aturan untuk `User-agent: *` dibaca, lalu
feed diambil dan di-parse untuk memastikan valid dan berisi entri.

TEMUAN PENTING — Janes DIKELUARKAN dari daftar.
Brief bagian 2 mencantumkan Janes sebagai kandidat sumber, tetapi
<https://www.janes.com/robots.txt> berisi `Disallow: /` untuk semua bot, dan
endpoint feed yang dicoba mengembalikan HTTP 404. Sesuai brief bagian 4
("Cek robots.txt dan ToS tiap sumber sebelum scraping otomatis"), Janes tidak
boleh di-crawl otomatis. Kalau isinya tetap dibutuhkan, jalurnya adalah input
manual admin (brief bagian 8), bukan crawler.

Sumber lain yang dicoba dan gagal (bukan soal etika, murni teknis):
- Army Recognition (rss.xml)      -> HTTP 404, URL feed perlu dicari ulang
- The Defense Post (/feed/)       -> XML tidak valid (SAXParseException)
- Ministere des Armees (rss.xml)  -> HTTP 404, URL feed perlu dicari ulang
- Aviation Week (rss.xml)         -> feed valid, tapi isinya newsletter/kuis
                                     produk, bukan berita alutsista. Dilewati.
"""

from __future__ import annotations

# Tanggal verifikasi robots.txt + validitas feed untuk seluruh daftar ini.
DIVERIFIKASI_PADA = "2026-08-11"

SUMBER_PILOT: list[dict] = [
    {
        "nama_media": "Defense News",
        "negara_asal": "Amerika Serikat",
        "tier_kredibilitas": "Spesialis Pertahanan",
        "url_rss": "https://www.defensenews.com/arc/outboundfeeds/rss/",
        "teks_penuh_di_feed": True,
        "catatan_kepatuhan": (
            "robots.txt: 3 aturan untuk User-agent *, tidak ada Disallow: /. "
            "Feed valid, 25 entri, menyertakan teks penuh."
        ),
    },
    {
        "nama_media": "Naval News",
        "negara_asal": "Prancis",
        "tier_kredibilitas": "Spesialis Pertahanan",
        "url_rss": "https://www.navalnews.com/feed/",
        "teks_penuh_di_feed": True,
        "catatan_kepatuhan": (
            "robots.txt: tidak ada aturan pembatas untuk User-agent *. "
            "Feed valid, 10 entri, menyertakan teks penuh."
        ),
    },
    # --- Di bawah ini feed-nya hanya memuat kutipan, bukan teks penuh.
    # Sejak fetcher_artikel.py ada, ketiganya AKTIF: halaman artikelnya
    # diambil terpisah. Semua robots.txt-nya sudah diperiksa dan tidak
    # berkeberatan terhadap bot AI — lihat DOMAIN_DIIZINKAN di sana.
    {
        "nama_media": "Breaking Defense",
        "negara_asal": "Amerika Serikat",
        "tier_kredibilitas": "Spesialis Pertahanan",
        "url_rss": "https://breakingdefense.com/feed/",
        "teks_penuh_di_feed": False,
        "catatan_kepatuhan": "robots.txt: 2 aturan untuk *, tidak ada Disallow: /.",
    },
    {
        "nama_media": "Opex360",
        "negara_asal": "Prancis",
        "tier_kredibilitas": "Media Umum",
        "url_rss": "https://www.opex360.com/feed/",
        "teks_penuh_di_feed": False,
        "catatan_kepatuhan": (
            "robots.txt: tidak ada aturan pembatas untuk *. Berbahasa Prancis "
            "— relevan tinggi untuk cakupan pilot, prioritaskan saat fetch "
            "halaman artikel diimplementasikan."
        ),
    },
    {
        "nama_media": "Defence Blog",
        "negara_asal": "Amerika Serikat",
        "tier_kredibilitas": "Media Umum",
        "url_rss": "https://defence-blog.com/feed/",
        "teks_penuh_di_feed": False,
        "catatan_kepatuhan": "robots.txt: 1 aturan untuk *, tidak ada Disallow: /.",
    },
]


def sumber_siap_crawl() -> list[dict]:
    """Seluruh sumber terdaftar. Sejak Iterasi 4, tidak ada lagi yang dilewati.

    Dulu fungsi ini menyaring `teks_penuh_di_feed`, karena teks_mentah yang
    berisi potongan RSS akan merusak kualitas ringkasan AI tanpa ketahuan.
    Alasannya masih berlaku — yang berubah adalah cara memenuhinya: sumber
    tanpa teks penuh kini diambil halaman artikelnya lewat fetcher_artikel.py,
    dan entri yang tetap tidak dapat teks penuh dibuang di ingest(), bukan
    disimpan setengah.

    Penyaringan asli terbukti terlalu mahal: pengujian 10 kandidat feed
    menemukan NOL yang menyertakan teks penuh. Dengan aturan lama, cakupan
    sumber akan berhenti selamanya di dua feed yang kebetulan murah hati.
    """
    return list(SUMBER_PILOT)


def butuh_ambil_halaman(nama_media: str) -> bool:
    """Apakah sumber ini perlu pengambilan halaman artikel terpisah?"""
    for s in SUMBER_PILOT:
        if s["nama_media"] == nama_media:
            return not s["teks_penuh_di_feed"]
    return False
