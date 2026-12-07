"""Ambil teks penuh dari halaman artikel, untuk feed yang hanya memuat kutipan.

KENAPA MODUL INI ADA
Sampai sekarang crawler hanya memakai feed yang menyertakan teks penuh, dan
`sumber_siap_crawl()` melewati sisanya. Pengujian terhadap 10 kandidat feed
menunjukkan asumsi di balik keputusan itu terbalik: feed berteks penuh adalah
PENGECUALIAN, bukan aturan. The Diplomat (96 entri), TASS (100), IDRW (30),
Breaking Defense, Opex360, dan Defence Blog semuanya hanya memuat kutipan
130-290 karakter. Defense News dan Naval News-lah yang tidak biasa.

Akibatnya kemampuan ini bukan pelengkap: tanpanya tidak ada jalan menambah
data sama sekali — feed baru buntu, dan GDELT (yang memang tidak mengembalikan
teks) ikut buntu.

KEPATUHAN (brief bagian 4)
Mengambil halaman artikel jauh lebih berat daripada mengambil feed, jadi
penjaganya dibuat berlapis dan sengaja GAGAL KE ARAH MENOLAK:

1. DAFTAR PUTIH domain, bukan daftar hitam. Domain yang tidak terdaftar
   ditolak tanpa dicoba. Ini yang membuat hasil GDELT — yang datang dari
   ratusan domain acak — tidak akan pernah tersentuh tanpa keputusan manusia
   lebih dulu.
2. robots.txt tetap diperiksa saat jalan, tidak sekadar percaya daftar putih.
   Daftar putih bisa basi; aturan situs bisa berubah kapan saja.
3. crawl-delay situs dihormati kalau ada, kalau tidak ada pakai
   JEDA_ANTAR_REQUEST milik fetcher_rss.
4. User-Agent DIIMPOR dari fetcher_rss, bukan disalin — identitas crawler
   tidak boleh bercabang jadi dua string yang bisa berbeda diam-diam.

YANG SENGAJA TIDAK DIAMBIL
The Diplomat dan IDRW dikeluarkan atas dasar etika, bukan teknis. Keduanya
mengizinkan `User-agent: *`, tapi memblokir gptbot, claudebot, ccbot,
google-extended, dan sejenisnya secara spesifik. Kita memang bukan bot-bot
itu — tetapi seluruh daftar itu punya satu kesamaan: mengambil teks untuk
diberikan ke model bahasa, yang persis dilakukan pipeline ini. Mengambilnya
berarti melakukan hal yang aturan tersebut dibuat untuk mencegah, hanya di
bawah nama yang belum sempat mereka daftarkan.

Sejalan dengan preseden Janes (lihat sumber_pilot.py): kalau isinya tetap
dibutuhkan, jalurnya input manual admin, bukan crawler.
"""

from __future__ import annotations

import time
from html.parser import HTMLParser
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from .fetcher_rss import JEDA_ANTAR_REQUEST, USER_AGENT

# Panjang minimum agar hasil ekstraksi dianggap layak dikirim ke AI.
#
# Di bawah ini teksnya dianggap gagal diekstrak, dan pemanggil harus melewati
# artikelnya — bukan meneruskan potongan seadanya. Alasannya sama dengan yang
# dulu membuat tiga feed dilewati: model yang diberi teks setengah tetap
# menghasilkan ringkasan yang terbaca wajar, jadi kegagalannya tidak terlihat
# di mana pun sampai ada yang membandingkannya dengan artikel aslinya.
#
# Angkanya diambil dari data nyata: artikel terpendek pada dua feed berteks
# penuh yang sudah dipakai berukuran ~1.400 karakter, sedangkan kutipan RSS
# yang ditolak berkisar 130-290 karakter. 800 berada di antara keduanya,
# cukup longgar untuk artikel pendek yang sah.
PANJANG_MIN_ARTIKEL = 800

# Domain yang robots.txt-nya sudah diperiksa manusia dan tidak berkeberatan
# terhadap bot AI. Tanggal pemeriksaan dicatat supaya bisa ditinjau ulang —
# aturan situs berubah, dan daftar tanpa tanggal adalah daftar yang tidak
# pernah tahu kapan ia kedaluwarsa.
DIPERIKSA_PADA = "2026-08-20"

DOMAIN_DIIZINKAN: frozenset[str] = frozenset(
    {
        # --- Siklus 4
        "breakingdefense.com",
        "www.opex360.com",
        "opex360.com",
        "defence-blog.com",
        "www.defensenews.com",
        "www.navalnews.com",
        "bharatshakti.in",
        "www.dailysabah.com",
        "asiapacificdefencereporter.com",
        "defence-industry.eu",
        "www.cnnindonesia.com",
        "www.koreaherald.com",
    }
)

# Domain yang diketahui TIDAK boleh diambil, disimpan terpisah dari sekadar
DOMAIN_DITOLAK: dict[str, str] = {
    "www.janes.com": "robots.txt: Disallow: / untuk semua bot",
    "janes.com": "robots.txt: Disallow: / untuk semua bot",
    "thediplomat.com": "memblokir gptbot/claudebot/ccbot — lihat docstring modul",
    "idrw.org": "memblokir gptbot/claudebot/ccbot — lihat docstring modul",
    "www.antaranews.com": "memblokir claudebot",
    "antaranews.com": "memblokir claudebot",
    "www.tempo.co": "memblokir gptbot/claudebot/ccbot/anthropic-ai dll.",
    "www.republika.co.id": "memblokir 11 bot AI termasuk claudebot",
    "thedefensepost.com": "memblokir gptbot/claudebot/ccbot dll.",
    "news.usni.org": "memblokir gptbot/claudebot/ccbot dll.",
    "en.yna.co.kr": "memblokir 12 bot AI termasuk claudebot",
    "www.financialexpress.com": "memblokir claudebot/claude-web/anthropic-ai dll.",
    "www.defenseone.com": "memblokir gptbot",
    "www.naval-technology.com": "memblokir gptbot",
    "www.army-technology.com": "memblokir gptbot",
    "www.airforce-technology.com": "memblokir gptbot",
    "www.analisidifesa.it": "memblokir ccbot",
    "www.edrmagazine.eu": "memblokir gptbot/bytespider/amazonbot",
    "www.shephardmedia.com": "memblokir google-extended/bytespider/amazonbot",
}


class TidakDiizinkan(RuntimeError):
    """Domain di luar daftar putih, atau robots.txt melarang.

    Dipisah dari galat jaringan biasa karena artinya beda: ini keputusan,
    bukan kegagalan, dan pemanggil tidak boleh mencobanya lagi nanti.
    """


class _PengurasArtikel(HTMLParser):
    """Ambil badan artikel dari HTML halaman.

    Memakai html.parser bawaan, konsisten dengan fetcher_rss yang menolak
    menambah BeautifulSoup demi HTML sederhana.

    Heuristiknya: kumpulkan isi tiap <p>, catat mana yang berada di dalam
    <article>. Kalau halaman punya <article>, hanya paragraf di dalamnya yang
    dipakai — itu penanda paling jelas yang diberikan penerbit tentang mana
    isi dan mana bukan. Kalau tidak ada, seluruh paragraf dipakai dan yang
    terlalu pendek disaring belakangan.
    """

    _ABAIKAN = {"script", "style", "nav", "footer", "aside", "form", "figure"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._dalam_abaikan = 0
        self._dalam_artikel = 0
        self._dalam_p = False
        self._buffer: list[str] = []
        self.paragraf: list[tuple[bool, str]] = []  # (di dalam <article>, teks)

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in self._ABAIKAN:
            self._dalam_abaikan += 1
        elif tag == "article":
            self._dalam_artikel += 1
        elif tag == "p" and not self._dalam_abaikan:
            self._dalam_p = True
            self._buffer = []

    def handle_endtag(self, tag: str) -> None:
        if tag in self._ABAIKAN:
            self._dalam_abaikan = max(0, self._dalam_abaikan - 1)
        elif tag == "article":
            self._dalam_artikel = max(0, self._dalam_artikel - 1)
        elif tag == "p" and self._dalam_p:
            teks = " ".join("".join(self._buffer).split())
            if teks:
                self.paragraf.append((self._dalam_artikel > 0, teks))
            self._dalam_p = False
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._dalam_p and not self._dalam_abaikan:
            self._buffer.append(data)

    def rakit(self, panjang_min_paragraf: int = 40) -> str:
        """Gabungkan paragraf jadi teks artikel.

        Paragraf pendek dibuang karena hampir selalu bukan isi: keterangan
        gambar, label berbagi, "Baca juga", dan potongan menu.
        """
        di_artikel = [t for dalam, t in self.paragraf if dalam]
        dipakai = di_artikel or [t for _, t in self.paragraf]
        return "\n".join(t for t in dipakai if len(t) >= panjang_min_paragraf)


# Cache robots.txt per host. Satu pengambilan per host per proses — memeriksa
# ulang untuk tiap artikel justru menambah beban ke situs yang sedang kita
# hormati aturannya.
_cache_robots: dict[str, RobotFileParser | None] = {}


def _robots(host: str, timeout: float) -> RobotFileParser | None:
    if host in _cache_robots:
        return _cache_robots[host]

    parser: RobotFileParser | None = None
    try:
        r = httpx.get(
            f"https://{host}/robots.txt",
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        )
        if r.status_code == 200:
            parser = RobotFileParser()
            parser.parse(r.text.splitlines())
    except httpx.HTTPError:
        # robots.txt tidak terjangkau. Dibiarkan None = izin tidak diketahui;
        # keputusannya diserahkan ke daftar putih, yang sudah diperiksa manusia.
        parser = None

    _cache_robots[host] = parser
    return parser


def domain_diizinkan(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in DOMAIN_DIIZINKAN


def alasan_ditolak(url: str) -> str | None:
    """Kenapa domain ini tidak boleh diambil. None kalau boleh."""
    host = (urlparse(url).hostname or "").lower()
    if host in DOMAIN_DITOLAK:
        return DOMAIN_DITOLAK[host]
    if host not in DOMAIN_DIIZINKAN:
        return "domain belum diverifikasi robots.txt/ToS oleh manusia"
    return None


def ambil_teks_artikel(url: str, timeout: float = 25.0) -> str:
    """Unduh satu halaman artikel dan kembalikan teks isinya.

    Mengembalikan string KOSONG bila hasil ekstraksi lebih pendek dari
    PANJANG_MIN_ARTIKEL — pemanggil harus memperlakukannya sebagai "tidak
    dapat teks", bukan sebagai teks pendek yang masih layak dipakai.

    Melempar TidakDiizinkan bila domainnya di luar daftar putih atau robots.txt
    melarang. Melempar httpx.HTTPError untuk kegagalan jaringan biasa.
    """
    alasan = alasan_ditolak(url)
    if alasan is not None:
        raise TidakDiizinkan(f"{url} tidak diambil — {alasan}")

    host = (urlparse(url).hostname or "").lower()
    rp = _robots(host, timeout)
    if rp is not None and not rp.can_fetch(USER_AGENT, url):
        raise TidakDiizinkan(f"{url} dilarang oleh robots.txt {host}")

    respons = httpx.get(
        url,
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    )
    respons.raise_for_status()

    # Halaman non-HTML (PDF, gambar) tidak punya artikel untuk diurai.
    tipe = respons.headers.get("content-type", "")
    if "html" not in tipe.lower():
        return ""

    p = _PengurasArtikel()
    p.feed(respons.text)
    teks = p.rakit()
    return teks if len(teks) >= PANJANG_MIN_ARTIKEL else ""


def jeda_untuk(url: str) -> float:
    """Jeda yang harus dipatuhi sebelum permintaan berikutnya ke host ini.

    Pakai crawl-delay situs kalau ada; kalau tidak, pakai jeda bawaan crawler.
    Yang lebih besar yang menang — situs boleh meminta lebih sabar, tidak boleh
    membuat kita lebih agresif dari kebijakan kita sendiri.
    """
    host = (urlparse(url).hostname or "").lower()
    rp = _cache_robots.get(host)
    bawaan = JEDA_ANTAR_REQUEST
    if rp is None:
        return bawaan
    try:
        cd = rp.crawl_delay(USER_AGENT)
    except Exception:  # noqa: BLE001 — parser bawaan bisa melempar untuk file aneh
        cd = None
    return max(bawaan, float(cd)) if cd else bawaan


# Anggaran waktu untuk mengambil halaman dari SATU host dalam satu run.
#
# Pengambilan berjalan berurutan, jadi satu host dengan crawl-delay besar bisa
# menahan seluruh antrean dan membuat sumber di belakangnya tidak pernah
# tersentuh — diam-diam, tanpa galat, hanya sumber yang selamanya kosong.
#
# Belum ada sumber terdaftar yang memicunya: Breaking Defense mencantumkan
# `Crawl-delay: 600`, tetapi di bawah grup `facebookexternalhit/*`, bukan `*`,
# jadi tidak berlaku untuk kita dan jatahnya tetap penuh. Penjaga ini dipasang
# justru karena hal seperti itu sempat SALAH DIBACA sebagai berlaku umum:
# perbedaan antara "600 detik untuk semua" dan "600 detik untuk satu bot"
# menentukan apakah satu run makan 2,5 jam atau 1 menit, dan menyimpulkannya
# dari waktu jalan yang lambat ternyata tidak bisa diandalkan.
#
# Sikapnya: sumber berjeda panjang mengambil LEBIH SEDIKIT halaman per run,
# bukan menunggu lebih lama, dan tidak pernah dengan mengabaikan jedanya.
ANGGARAN_WAKTU_PER_SUMBER = 180.0


def kuota_wajar(url: str, anggaran: float = ANGGARAN_WAKTU_PER_SUMBER) -> int:
    """Berapa halaman yang muat diambil dari host ini dalam satu run.

    Jeda pertama tidak dihitung (permintaan pertama tidak perlu menunggu),
    karena itu `+ 1`. Selalu minimal 1: sumber berjeda ekstrem tetap maju satu
    artikel per run, bukan berhenti total.
    """
    host = (urlparse(url).hostname or "").lower()
    _robots(host, 25.0)  # isi cache supaya jeda_untuk() punya bahan
    jeda = jeda_untuk(url)
    return max(1, int(anggaran // jeda) + 1)


def lengkapi_teks(entri_list, verbose: bool = True) -> dict[str, int]:
    """Isi `entri.teks` untuk entri yang teksnya terlalu pendek.

    Mengubah objek di tempat dan mengembalikan statistik. Entri yang gagal
    dilengkapi dibiarkan apa adanya — pemanggil (`ingest`) yang memutuskan
    melewatinya, karena di sanalah konteks soal apa yang layak disimpan.
    """
    stat = {
        "dicoba": 0, "berhasil": 0, "ditolak": 0, "gagal": 0,
        "terlalu_pendek": 0, "diblokir": 0,
    }
    perlu = [e for e in entri_list if len(e.teks) < PANJANG_MIN_ARTIKEL]

    # Host yang sudah menjawab 403/429 pada run ini. Mengetuknya terus tidak
    # akan berhasil (Cloudflare memberi tantangan JS yang tidak bisa dijawab
    # klien ini) dan hanya memperkuat penandaan bot. Dilewati sampai run
    # berikutnya, tanpa mencoba menembus pemblokirannya.
    host_diblokir: set[str] = set()

    for i, entri in enumerate(perlu):
        host = (urlparse(entri.url).hostname or "").lower()
        if host in host_diblokir:
            stat["diblokir"] += 1
            continue
        if i > 0:
            time.sleep(jeda_untuk(entri.url))
        stat["dicoba"] += 1
        # Keberhasilan dilaporkan, bukan hanya kegagalan.
        #
        # Sebelumnya fungsi ini diam total selama berhasil, jadi "sedang
        # mengambil 15 halaman dengan lancar" dan "tersangkut di halaman
        # kedua" terlihat persis sama dari luar. Ketidakjelasan itu sempat
        # membuat sebuah run dihentikan dan didiagnosis keliru sebagai masalah
        # crawl-delay, padahal jedanya tidak pernah berlaku untuk kita.
        awal = time.monotonic()
        try:
            teks = ambil_teks_artikel(entri.url)
        except TidakDiizinkan as exc:
            stat["ditolak"] += 1
            if verbose:
                print(f"      - {exc}")
            continue
        except httpx.HTTPStatusError as exc:
            stat["gagal"] += 1
            kode = exc.response.status_code
            tantangan = exc.response.headers.get("cf-mitigated")
            if kode in (403, 429):
                host_diblokir.add(host)
            if verbose:
                rincian = f"{kode} {tantangan}" if tantangan else str(kode)
                tambahan = (
                    f" -> {host} dilewati sampai run berikutnya"
                    if host in host_diblokir else ""
                )
                print(f"      ! HTTP {rincian} pada {entri.url[:70]}{tambahan}")
            continue
        except Exception as exc:  # noqa: BLE001 — satu artikel gagal tidak boleh
            # menghentikan sisanya; kegagalan dicetak, bukan disembunyikan.
            stat["gagal"] += 1
            if verbose:
                print(f"      ! {type(exc).__name__} pada {entri.url[:70]}")
            continue

        if teks:
            entri.teks = teks
            stat["berhasil"] += 1
        else:
            stat["terlalu_pendek"] += 1

        if verbose:
            print(
                f"      {i + 1}/{len(perlu)} "
                f"{'ok' if teks else 'pendek'} "
                f"{len(teks):6} char {time.monotonic() - awal:5.1f}s "
                f"{entri.judul[:48]}"
            )

    return stat
