"""Daftar sumber crawler.

Bermula sebagai cakupan pilot Siklus 2 (Prancis x matra udara); sejak
Siklus 5 cakupannya sebelas negara.

Semua entri di bawah SUDAH diverifikasi dengan skrip pengecekan: robots.txt
diambil dan aturan untuk `User-agent: *` dibaca, lalu feed diambil dan
di-parse untuk memastikan valid dan berisi entri. Sejak Siklus 4 pemeriksaan
robots.txt juga membaca aturan untuk bot pengumpul teks AI secara terpisah
(lihat DITOLAK_ETIKA di bawah), dan sejak Siklus 5 ekstraksi halaman diuji
pada tiga sampel per sumber sebelum sumbernya didaftarkan.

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
        "catatan_kepatuhan": (
            "robots.txt: 2 aturan untuk *, tidak ada Disallow: /. Mencantumkan "
            "Crawl-delay: 600 detik, tetapi di bawah grup facebookexternalhit/* "
            "— bukan untuk User-agent *, jadi tidak berlaku bagi crawler ini. "
            "Dicatat karena sempat terbaca keliru sebagai aturan umum."
        ),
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
    # --- Ditambahkan Siklus 5 (20 Agustus 2026) --------------------------
    # Dipilih untuk MENYEIMBANGKAN cakupan negara, bukan menambah volume.
    # Sebelum ini AS memegang 47 dari 68 berita; menambah sumber Amerika lagi
    # justru memperparah ketimpangan yang jadi alasan siklus ini ada.
    {
        "nama_media": "Bharat Shakti",
        "negara_asal": "India",
        "tier_kredibilitas": "Spesialis Pertahanan",
        "url_rss": "https://bharatshakti.in/feed/",
        "teks_penuh_di_feed": False,
        "catatan_kepatuhan": (
            "robots.txt: 8 aturan untuk *, tidak ada Disallow: / dan tidak ada "
            "larangan bot AI. Ekstraksi halaman diuji 3 sampel: 2.576-9.563 "
            "karakter, ketiganya lolos ambang."
        ),
    },
    {
        "nama_media": "Daily Sabah (Pertahanan)",
        "negara_asal": "Turki",
        "tier_kredibilitas": "Media Umum",
        "url_rss": "https://www.dailysabah.com/rss/business/defense",
        "teks_penuh_di_feed": False,
        "catatan_kepatuhan": (
            "robots.txt: 14 aturan untuk *, tidak ada larangan bot AI. Feed "
            "khusus rubrik pertahanan, bukan berita umum. Ekstraksi halaman "
            "diuji 3 sampel: 1.412-7.904 karakter."
        ),
    },
    {
        "nama_media": "Asia Pacific Defence Reporter",
        "negara_asal": "Australia",
        "tier_kredibilitas": "Spesialis Pertahanan",
        "url_rss": "https://asiapacificdefencereporter.com/feed/",
        "teks_penuh_di_feed": False,
        "catatan_kepatuhan": (
            "robots.txt: 1 aturan untuk *, tidak ada larangan bot AI. Kutipan "
            "feed sudah panjang (median 2.790 karakter) tetapi tetap diambil "
            "halamannya — panjang yang mirip tidak membuktikan feed memuat "
            "artikel utuh, dan ambang PANJANG_MIN_ARTIKEL tidak bisa "
            "membedakan keduanya."
        ),
    },
    {
        "nama_media": "Defence Industry Europe",
        "negara_asal": "Uni Eropa",
        "tier_kredibilitas": "Spesialis Pertahanan",
        "url_rss": "https://defence-industry.eu/feed/",
        "teks_penuh_di_feed": False,
        "catatan_kepatuhan": (
            "robots.txt: 1 aturan untuk *, tidak ada larangan bot AI. Kutipan "
            "feed 2.983 karakter sedangkan halaman penuhnya 5.426-6.034 — "
            "bukti feed-nya memang terpotong."
        ),
    },
    # --- Sumber berita UMUM: perlu penjaga topik sebelum diambil halamannya.
    {
        "nama_media": "CNN Indonesia",
        "negara_asal": "Indonesia",
        "tier_kredibilitas": "Media Umum",
        "url_rss": "https://www.cnnindonesia.com/nasional/rss",
        "teks_penuh_di_feed": False,
        "berita_umum": True,
        "catatan_kepatuhan": (
            "robots.txt: tidak ada aturan pembatas untuk * dan tidak ada "
            "larangan bot AI — satu-satunya media Indonesia dari empat yang "
            "diuji yang demikian. Feed berita umum: dari 100 entri, penjaga "
            "topik meloloskan 2."
        ),
    },
    {
        "nama_media": "Korea Herald",
        "negara_asal": "Korea Selatan",
        "tier_kredibilitas": "Media Umum",
        "url_rss": "https://www.koreaherald.com/rss/newsAll",
        "teks_penuh_di_feed": False,
        "berita_umum": True,
        "catatan_kepatuhan": (
            "robots.txt: 5 aturan untuk *, tidak ada larangan bot AI. Feed "
            "berita umum: dari 50 entri, penjaga topik meloloskan 4."
        ),
    },
]

# Sumber yang LOLOS pemeriksaan tetapi sengaja belum dipakai.
#
# Bukan daftar tugas, melainkan catatan keputusan: keduanya media Amerika
# berteks penuh dengan robots.txt bersih, jadi secara teknis paling mudah
# dipakai. Justru itu alasannya ditahan — porsi AS sudah 47 dari 68 berita,
# dan menambah keduanya memperbesar ketimpangan yang sedang diperbaiki.
# Dipakai nanti kalau cakupan negara lain sudah cukup tebal.
DITAHAN_SENGAJA: list[dict] = [
    {
        "nama_media": "The War Zone",
        "url_rss": "https://www.twz.com/feed",
        "alasan": "39 entri berteks penuh (median 9.980 karakter), robots.txt "
                  "bersih — ditahan karena menambah dominasi AS.",
    },
    {
        "nama_media": "Air & Space Forces Magazine",
        "url_rss": "https://www.airandspaceforces.com/feed/",
        "alasan": "9 entri berteks penuh (median 6.038 karakter), robots.txt "
                  "bersih — ditahan karena menambah dominasi AS.",
    },
]

# Kandidat yang DITOLAK atas dasar etika, hasil pemeriksaan 20 Agustus 2026.
#
# Semuanya mengizinkan `User-agent: *` dan secara teknis bisa diambil. Semuanya
# memblokir bot pengumpul teks untuk model bahasa secara spesifik. Sikap proyek
# ini sama dengan pada The Diplomat dan IDRW: nama kita belum terdaftar di sana
# bukan izin, hanya keterlambatan administratif mereka.
#
# TEMUAN YANG LAYAK DICATAT: dari empat media Indonesia yang diuji, TIGA
# memblokir claudebot (Antara, Tempo, Republika). Artinya liputan Indonesia
# atas pertahanan Indonesia sendiri hampir seluruhnya tertutup bagi crawler
# ini — konsekuensi yang tidak terlihat sampai robots.txt-nya benar-benar
# dibaca satu per satu.
DITOLAK_ETIKA: dict[str, str] = {
    "Antara News": "memblokir claudebot",
    "Tempo": "memblokir gptbot, claudebot, claude-web, ccbot, anthropic-ai, dll.",
    "Republika": "memblokir 11 bot AI termasuk claudebot",
    "The Defense Post": "memblokir gptbot, claudebot, ccbot, google-extended, dll.",
    "USNI News": "memblokir gptbot, claudebot, ccbot, google-extended, dll.",
    "Yonhap": "memblokir 12 bot AI termasuk claudebot",
    "Financial Express (Defence)": "memblokir claudebot, claude-web, anthropic-ai, dll.",
    "Defense One": "memblokir gptbot",
    "Naval/Army/Airforce Technology": "memblokir gptbot",
    "Analisi Difesa": "memblokir ccbot",
    "EDR Magazine": "memblokir gptbot, bytespider, amazonbot",
    "Shephard Media": "memblokir google-extended, bytespider, amazonbot",
}


def sumber_siap_crawl() -> list[dict]:
    """Seluruh sumber terdaftar. Sejak Siklus 4, tidak ada lagi yang dilewati.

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


def berita_umum(nama_media: str) -> bool:
    """Apakah feed ini berita umum, bukan khusus pertahanan?

    Sumber semacam ini harus melewati penjaga topik (crawler/filter_topik.py)
    sebelum halamannya diunduh. Bawaannya False: sumber yang tidak menyatakan
    dirinya berita umum diperlakukan sebagai media pertahanan, sesuai keadaan
    seluruh daftar sebelum Siklus 5.
    """
    for s in SUMBER_PILOT:
        if s["nama_media"] == nama_media:
            return bool(s.get("berita_umum", False))
    return False
