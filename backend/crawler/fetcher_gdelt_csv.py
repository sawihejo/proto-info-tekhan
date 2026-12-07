"""Jalur GKG CSV: berkas statis GDELT -> EntriGdelt, tanpa DOC API.

DOC API 2.0 (crawler/fetcher_gdelt.py) memberi hasil bagus tapi tidak bisa
diandalkan untuk sapuan rutin: pada 21 Agustus 2026 sapuan 26 kueri berhenti
setelah 2 kueri karena batas laju, padahal jedanya sudah 6 detik — lebih
longgar dari "one every 5 seconds" yang diminta pesan errornya. Modul ini
memakai jalur yang direkomendasikan GDELT sendiri untuk pengguna volume
tinggi: berkas statis yang diunduh, bukan API. Tidak ada batas laju, tidak
ada kunci API, tidak ada akun.

KEPUTUSAN DESAIN TERPENTING: tema GKG TIDAK dipakai untuk menyeleksi.

Diukur pada berkas nyata 20260821074500 (761 baris):

    saringan                                           lolos
    tema GKG (MILITARY/TAX_WEAPONS/ARMEDCONFLICT)
      + negara terdeteksi GKG                          98  <- presisi ~10%
    filter_negara.py proyek ini (atas judul)           60
      + filter_topik.py proyek ini                      7  <- presisi ~80%

Tema GKG terlalu longgar untuk cakupan proyek ini: TAX_MILITARY_TITLE cocok
pada penyebutan pangkat apa pun, dan V1Locations menandai negara mana pun
yang disinggung — termasuk negara asal medianya sendiri. Hasilnya berita
Colgate India, Carlsberg, dan King Charles ikut lolos. Sembilan puluh delapan
baris itu juga memuat lagi kelas positif-palsu wajib militer yang sudah
ditangani FRASA_BATAL di filter_topik.py.

Maka GKG dipakai HANYA sebagai penemu URL dan judul; seleksinya diserahkan
ke dua filter proyek yang sudah teruji sejak Siklus 4. Konsekuensi yang
disengaja: tidak ada kosakata baru yang perlu dipelihara, dan setiap
perubahan presisi jalur ini otomatis mengikuti perbaikan filter yang sama
dipakai jalur RSS.
"""

from __future__ import annotations

import re
import zipfile
from datetime import date, datetime, timedelta
from io import BytesIO

import httpx

from .fetcher_gdelt import DOMAIN_DILARANG, EntriGdelt
from .filter_negara import cocok_negara
from .filter_topik import bertopik_pertahanan

# Berkas GKG 2.0 terbit tiap 15 menit, ~3,5 MB terkompresi. Nama berkasnya
# stempel waktu UTC pada kelipatan 15 menit.
POLA_URL = "http://data.gdeltproject.org/gdeltv2/{stempel}.gkg.csv.zip"

# Indeks kolom GKG 2.1 yang dipakai. Berkasnya tab-delimited 27 kolom tanpa
# baris header, jadi indeksnya harus ditulis eksplisit di sini. Rujukan:
# "GDELT GKG Codebook V2.1", diverifikasi terhadap berkas nyata 21 Agustus 2026.
KOL_TANGGAL = 1
KOL_DOMAIN = 3
KOL_URL = 4
KOL_TERJEMAHAN = 25
KOL_EXTRAS = 26
JUMLAH_KOLOM = 27

_POLA_JUDUL = re.compile(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", re.DOTALL)
_POLA_BAHASA_SUMBER = re.compile(r"srclc:([a-z]{2,3})")

# Entitas HTML yang benar-benar muncul di PAGE_TITLE berkas nyata. Sengaja
# tidak memakai html.unescape(): judul GKG kadang memuat markup separuh jadi,
# dan unescape penuh pernah mengubah "&lt;script" menjadi tag hidup di jalur
# lain. Yang dibutuhkan di sini cuma beberapa entitas yang memang terlihat.
_ENTITAS = {
    "&#x2013;": "-", "&#x2014;": "-", "&amp;": "&", "&#39;": "'",
    "&quot;": '"', "&#x27;": "'", "&lt;": "<", "&gt;": ">", "&nbsp;": " ",
}


def _bersihkan_judul(mentah: str) -> str:
    for entitas, ganti in _ENTITAS.items():
        mentah = mentah.replace(entitas, ganti)
    return " ".join(mentah.split())[:500]


def stempel_waktu_harian(hari: date, per_hari: int = 12) -> list[str]:
    """Stempel waktu berkas GKG yang tersebar merata sepanjang satu hari.

    GDELT menerbitkan 96 berkas per hari. Mengambil semuanya berarti ~350 MB
    per hari untuk sekitar 480 kandidat — jauh melebihi kapasitas antrean AI
    yang diproses Ollama lokal. Pencuplikan berkala dipilih daripada mengambil
    96 berkas berurutan lalu berhenti: berita pertahanan tidak tersebar merata
    sepanjang hari (zona waktu Asia dan Amerika terbit di jam berbeda), jadi
    12 berkas yang tersebar menangkap lebih banyak ragam daripada 12 berkas
    dari tiga jam yang sama.
    """
    if per_hari < 1:
        raise ValueError("per_hari minimal 1")
    langkah_menit = max(15, (24 * 60) // per_hari // 15 * 15)

    stempel: list[str] = []
    menit = 0
    while menit < 24 * 60 and len(stempel) < per_hari:
        waktu = datetime(hari.year, hari.month, hari.day) + timedelta(minutes=menit)
        stempel.append(waktu.strftime("%Y%m%d%H%M%S"))
        menit += langkah_menit
    return stempel


def _urai_baris(kolom: list[str]) -> EntriGdelt | None:
    """Satu baris GKG -> EntriGdelt, atau None kalau tidak lolos filter.

    Pencocokan negara dan topik dilakukan atas JUDUL saja, sama seperti jalur
    DOC API — GKG juga tidak memberi teks artikel. Lihat catatan di
    sapu_gdelt._baris() tentang kenapa gagal ke arah konservatif memang yang
    diinginkan untuk sinyal selemah judul.
    """
    if len(kolom) < JUMLAH_KOLOM:
        return None

    cocok_judul = _POLA_JUDUL.search(kolom[KOL_EXTRAS])
    if not cocok_judul:
        return None
    judul = _bersihkan_judul(cocok_judul.group(1))
    if not judul:
        return None

    if not bertopik_pertahanan(judul, ""):
        return None
    cocokan = cocok_negara(judul, "")
    if not cocokan:
        return None

    domain = (kolom[KOL_DOMAIN] or "").strip().lower()
    if not domain or domain in DOMAIN_DILARANG:
        return None

    url = (kolom[KOL_URL] or "").strip()
    if not url.startswith("http"):
        return None

    try:
        tanggal = datetime.strptime(kolom[KOL_TANGGAL][:8], "%Y%m%d").date()
    except (ValueError, IndexError):
        tanggal = None

    bahasa = None
    cocok_bahasa = _POLA_BAHASA_SUMBER.search(kolom[KOL_TERJEMAHAN] or "")
    if cocok_bahasa:
        bahasa = cocok_bahasa.group(1)[:10]

    # `kode_negara_diminta` pada jalur DOC API berarti "negara yang dicari
    # kueri ini". Jalur CSV tidak menargetkan negara sama sekali — penemuannya
    # tak terarah — jadi diisi negara yang benar-benar ditemukan filter, bukan
    # negara yang diminta. Dipilih deterministik (urutan abjad) supaya
    # menjalankan ulang berkas yang sama menghasilkan baris yang sama.
    kode_ditemukan = sorted(cocokan)[0]

    return EntriGdelt(
        judul=judul,
        url=url,
        tanggal_terbit=tanggal,
        bahasa=bahasa,
        domain=domain,
        # GKG tidak punya kolom negara penerbit seperti DOC API. Dikosongkan,
        # bukan ditebak dari TLD domain: tebakan itu salah untuk .com/.net dan
        # kolomnya memang cuma metadata, tidak dipakai menyeleksi apa pun.
        negara_sumber=None,
        kueri=f"gkg-csv:{kolom[KOL_TANGGAL][:14]}",
        kode_negara_diminta=kode_ditemukan,
    )


def ambil_satu_berkas(stempel: str, timeout: float = 120.0,
                      verbose: bool = True) -> list[EntriGdelt]:
    """Unduh, saring, lalu BUANG satu berkas GKG.

    Berkasnya tidak disimpan ke disk: permanen tersedia di server GDELT, jadi
    menyimpannya hanya menumpuk ~42 MB per hari untuk sesuatu yang bisa
    diunduh ulang kapan saja. Diproses dari memori lewat BytesIO.
    """
    url = POLA_URL.format(stempel=stempel)
    try:
        respons = httpx.get(url, timeout=timeout, follow_redirects=True)
    except httpx.HTTPError as exc:
        if verbose:
            print(f"  ! {stempel} gagal diunduh: {exc}")
        return []

    if respons.status_code == 404:
        # Wajar, bukan kesalahan: berkas untuk jam yang belum lewat memang
        # belum terbit. Jalur ini yang kena kalau `sejak`/`sampai` menyentuh
        # hari ini.
        if verbose:
            print(f"  - {stempel} belum terbit")
        return []
    if respons.status_code != 200:
        if verbose:
            print(f"  ! {stempel} HTTP {respons.status_code}")
        return []

    try:
        arsip = zipfile.ZipFile(BytesIO(respons.content))
        isi = arsip.read(arsip.namelist()[0]).decode("utf-8", errors="replace")
    except (zipfile.BadZipFile, IndexError, UnicodeError) as exc:
        if verbose:
            print(f"  ! {stempel} arsip rusak: {exc}")
        return []

    entri: list[EntriGdelt] = []
    jumlah_baris = 0
    for baris in isi.split("\n"):
        if not baris.strip():
            continue
        jumlah_baris += 1
        hasil = _urai_baris(baris.split("\t"))
        if hasil is not None:
            entri.append(hasil)

    if verbose:
        print(f"  {stempel}: {jumlah_baris} baris -> {len(entri)} lolos filter")
    return entri


def ambil_rentang(sejak: date, sampai: date, per_hari: int = 12,
                  verbose: bool = True) -> list[EntriGdelt]:
    """Kumpulkan entri dari rentang tanggal, `per_hari` berkas tiap harinya."""
    if sampai < sejak:
        raise ValueError("`sampai` mendahului `sejak`")

    hari_list: list[date] = []
    kursor = sejak
    while kursor <= sampai:
        hari_list.append(kursor)
        kursor += timedelta(days=1)

    if verbose:
        total = len(hari_list) * per_hari
        print(
            f"Sapuan GKG CSV: {len(hari_list)} hari x {per_hari} berkas = "
            f"{total} berkas (~{total * 35 // 10} MB diunduh, tidak disimpan)"
        )

    semua: list[EntriGdelt] = []
    for hari in hari_list:
        for stempel in stempel_waktu_harian(hari, per_hari):
            semua.extend(ambil_satu_berkas(stempel, verbose=verbose))
    return semua
