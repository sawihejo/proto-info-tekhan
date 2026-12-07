"""Ambil entri berita dari RSS feed.

Kepatuhan (brief bagian 4):
- User-Agent mengidentifikasi diri, bukan menyamar sebagai browser biasa.
- Jeda JEDA_ANTAR_REQUEST detik antar pengambilan feed.
- Pemanggil bertanggung jawab menjalankan ini maksimal 1x/hari per sumber
  (lihat scheduler.py).
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import date, datetime
from html.parser import HTMLParser

import feedparser
import httpx

JEDA_ANTAR_REQUEST = 3.0  # detik, sesuai brief bagian 4

# Kode bahasa ISO 639 asli: 2-3 huruf kecil, opsional diikuti wilayah
# ("en", "id", "en-US"). Dipakai memvalidasi tag <language> feed sebelum
# dipercaya — lihat _bahasa_aman() untuk kenapa validasi ini perlu ada.
_POLA_KODE_BAHASA = re.compile(r"^[a-z]{2,3}(-[a-z]{2,3})?$")


def _bahasa_aman(mentah: str | None) -> str | None:
    """Kode bahasa dari tag <language> feed, atau None kalau tidak masuk akal.

    Ditemukan lewat kegagalan nyata: feed Korea Herald mengisi <language>
    dengan "The korea Herald" alih-alih kode ISO seperti "en". Kolom
    `berita.bahasa` di database dibatasi VARCHAR(10), dan nilai sampah itu
    membuat SELURUH transaksi ingest gagal — bukan cuma satu baris. Feed
    yang berisi metadata sampah harus diperlakukan sama seperti feed yang
    tidak mengisi tag ini sama sekali: bahasa tidak diketahui, bukan error.
    """
    if not mentah:
        return None
    kandidat = mentah.strip().split("-")[0].lower()
    if not _POLA_KODE_BAHASA.match(kandidat):
        return None
    return kandidat

USER_AGENT = (
    "RisetOSINT-DashboardPertahanan/0.1 (proyek skripsi; "
    "agregasi berita terbuka; kontak lewat institusi)"
)


@dataclass
class EntriBerita:
    judul: str
    url: str
    tanggal_terbit: date | None
    teks: str
    bahasa: str | None
    nama_media: str


class _PembersihHTML(HTMLParser):
    """Buang tag HTML dari isi feed.

    Pakai html.parser bawaan Python, bukan BeautifulSoup — isi RSS full-text
    umumnya HTML sederhana, jadi tidak sepadan menambah dependensi.
    """

    def __init__(self) -> None:
        super().__init__()
        self._bagian: list[str] = []
        self._lewati = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in ("script", "style"):
            self._lewati = True
        elif tag in ("p", "br", "div", "li", "h1", "h2", "h3"):
            self._bagian.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._lewati = False

    def handle_data(self, data: str) -> None:
        if not self._lewati:
            self._bagian.append(data)

    def teks(self) -> str:
        gabung = "".join(self._bagian)
        baris = [b.strip() for b in gabung.splitlines()]
        return "\n".join(b for b in baris if b)


def bersihkan_html(html: str) -> str:
    p = _PembersihHTML()
    p.feed(html)
    return p.teks()


def _ambil_isi(entri) -> str:
    """Ambil badan artikel terpanjang yang tersedia di entri feed."""
    kandidat: list[str] = []
    if getattr(entri, "content", None):
        kandidat.extend(c.get("value", "") for c in entri.content)
    if getattr(entri, "summary", None):
        kandidat.append(entri.summary)
    if not kandidat:
        return ""
    return bersihkan_html(max(kandidat, key=len))


def _ambil_tanggal(entri) -> date | None:
    for atribut in ("published_parsed", "updated_parsed"):
        nilai = getattr(entri, atribut, None)
        if nilai:
            return datetime(*nilai[:6]).date()
    return None


def ambil_dari_rss(url_rss: str, nama_media: str, timeout: float = 20.0) -> list[EntriBerita]:
    """Ambil dan parse satu feed. Melempar httpx.HTTPError kalau gagal ambil."""
    respons = httpx.get(
        url_rss,
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    )
    respons.raise_for_status()

    terurai = feedparser.parse(respons.content)
    bahasa = _bahasa_aman(terurai.feed.get("language"))

    hasil: list[EntriBerita] = []
    for entri in terurai.entries:
        judul = (entri.get("title") or "").strip()
        tautan = (entri.get("link") or "").strip()
        if not judul or not tautan:
            continue
        hasil.append(
            EntriBerita(
                judul=judul,
                url=tautan,
                tanggal_terbit=_ambil_tanggal(entri),
                teks=_ambil_isi(entri),
                bahasa=bahasa,
                nama_media=nama_media,
            )
        )
    return hasil


def ambil_banyak_feed(sumber_list: list[dict]) -> dict[str, list[EntriBerita]]:
    """Ambil beberapa feed berurutan dengan jeda antar-request.

    Sengaja berurutan, bukan paralel: mempercepatnya dengan concurrency justru
    melanggar semangat rate limiting di brief bagian 4.
    """
    hasil: dict[str, list[EntriBerita]] = {}
    for i, sumber in enumerate(sumber_list):
        if i > 0:
            time.sleep(JEDA_ANTAR_REQUEST)
        nama = sumber["nama_media"]
        try:
            hasil[nama] = ambil_dari_rss(sumber["url_rss"], nama)
        except Exception as exc:  # noqa: BLE001 — satu feed gagal tidak boleh
            # menghentikan yang lain; kegagalan dicatat, bukan disembunyikan.
            print(f"  ! gagal ambil {nama}: {type(exc).__name__}: {exc}")
            hasil[nama] = []
    return hasil
