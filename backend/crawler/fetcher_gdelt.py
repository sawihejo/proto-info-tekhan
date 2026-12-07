"""Ambil kandidat berita dari GDELT DOC API 2.0.

APA YANG GDELT BERIKAN, DAN APA YANG TIDAK
GDELT mengembalikan METADATA saja: judul, URL, tanggal, domain, bahasa,
negara penerbit. **Tidak ada teks artikel.** Itu bukan kekurangan yang bisa
disiasati — memang bukan itu yang disediakan API-nya.

Konsekuensinya menentukan bentuk seluruh modul ini: hasil GDELT TIDAK bisa
langsung jadi baris `berita`, karena pipeline AI butuh teks penuh dan model
yang diberi judul saja akan menghasilkan ringkasan yang terbaca wajar tapi
dikarang. Jadi hasilnya masuk tabel `kandidat_berita` sebagai petunjuk, lalu
teksnya diambil terpisah lewat fetcher_artikel.py untuk domain yang sudah
diverifikasi, atau ditempel manual oleh admin untuk sisanya.

KENAPA GDELT TETAP DIPAKAI
Dua hal yang tidak bisa dilakukan RSS:
1. Menjangkau ke belakang. Feed RSS hanya memuat 10-100 entri terbaru, jadi
   rentang "Januari 2025 sampai hari ini" (brief bagian 2) mustahil dipenuhi
   olehnya. GDELT bisa: kueri untuk 2025 mengembalikan artikel Oktober-Desember
   2025 yang sudah lama hilang dari feed mana pun.
2. Menjawab brief bagian 14 — "validasi ketersediaan volume berita aktual
   untuk tiap negara" — tanpa mengunduh satu pun halaman.

BATAS LAJU
Diverifikasi langsung, bukan dari dokumentasi: **1 permintaan per 5 detik**.
Lebih cepat dari itu dibalas HTTP 429 dengan badan TEKS BIASA, bukan JSON —
dan cooldown-nya cukup panjang, sehingga memaksa terus justru memperlamanya.
JEDA_ANTAR_REQUEST di sini 6 detik, marginnya sengaja lebar.

ETIKA (brief bagian 4)
- Modul ini HANYA memanggil API GDELT. Tidak satu pun domain hasilnya
  disentuh di sini — pengambilan halaman adalah urusan fetcher_artikel.py,
  yang punya daftar putihnya sendiri.
- Yang disimpan hanya judul + tautan + domain, bentuk yang justru diminta
  brief bagian 4: "ditampilkan sebagai link ke sumber asli, bukan reproduksi
  teks penuh".
- Domain yang sudah diketahui melarang dibuang di titik pengambilan, supaya
  tidak pernah muncul sebagai petunjuk sekalipun.
- `sourcecountry` dari GDELT TIDAK PERNAH dipakai sebagai bukti negara subjek.
  Itu negara PENERBIT. Memakainya sebagai bukti akan mengulang kesalahan
  "Thales Australia" dalam skala industri: setiap artikel terbitan Australia
  akan tertandai AUS. Disimpan sebagai metadata, tidak lebih.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import date, datetime

import httpx

from .fetcher_rss import USER_AGENT

URL_API = "https://api.gdeltproject.org/api/v2/doc/doc"

# Batas keras API adalah 1 per 5 detik. 6 memberi margin — selisih 1 detik
# jauh lebih murah daripada kena cooldown.
JEDA_ANTAR_REQUEST = 6.0

# Lama menunggu setelah kena 429.
#
# 180 detik, bukan 60. Diukur, bukan ditebak: setelah beberapa permintaan
# beruntun yang melanggar batas, jeda 45 detik masih meloloskan satu
# permintaan, tetapi 60 detik TIDAK — cooldown GDELT jelas memanjang seiring
# pelanggaran berulang, bukan tetap. Menunggu tiga menit sekali jauh lebih
# murah daripada sapuan yang berhenti separuh jalan dan harus diulang.
JEDA_PULIH = 180.0
MAKS_RECORD = 250

# Domain yang tidak boleh muncul bahkan sebagai petunjuk. Alasannya ditulis
# supaya tidak ada yang menambahkannya kembali tanpa membacanya lebih dulu.
# Daftar ini SENGAJA jauh lebih pendek daripada DOMAIN_DITOLAK di
# fetcher_artikel.py, dan perbedaannya bukan kelalaian.
#
# Yang disimpan di sini hanya PETUNJUK: judul, tautan, tanggal. Menyimpan
# petunjuk lalu membukanya di peramban adalah OSINT biasa — tidak ada teks yang
# diambil mesin, tidak ada yang diberikan ke model bahasa. Karena itu domain
# yang memblokir bot AI (Antara, USNI, The Defense Post, dan seterusnya) tetap
# boleh muncul sebagai petunjuk; yang mencegah teksnya terambil otomatis adalah
# daftar putih di fetcher_artikel.py, bukan daftar ini.
#
# Janes berbeda: robots.txt-nya melarang SELURUH akses bot, jadi menyimpannya
# sebagai petunjuk pun sudah melewati batas yang mereka nyatakan.
DOMAIN_DILARANG: dict[str, str] = {
    "janes.com": "robots.txt: Disallow: / untuk semua bot",
    "www.janes.com": "robots.txt: Disallow: / untuk semua bot",
}


class BatasLajuGdelt(RuntimeError):
    """HTTP 429 dari GDELT.

    Dipisah dari HTTPError biasa karena penanganannya berbeda: mundur lalu
    berhenti, bukan coba lagi cepat-cepat.
    """


@dataclass
class EntriGdelt:
    """Satu petunjuk dari GDELT. Perhatikan: tidak ada field teks."""

    judul: str
    url: str
    tanggal_terbit: date | None
    bahasa: str | None
    domain: str
    # Negara PENERBIT menurut GDELT — metadata, bukan bukti negara subjek.
    negara_sumber: str | None
    # Kueri yang menemukannya. Padanan `catatan_filter` untuk kandidat: tanpa
    # ini tidak ada cara menjawab "kenapa petunjuk ini ada di sini".
    kueri: str
    kode_negara_diminta: str


def _format_waktu(t: date, akhir_hari: bool = False) -> str:
    return t.strftime("%Y%m%d") + ("235959" if akhir_hari else "000000")


def _urai_seendate(nilai: str) -> date | None:
    """Ubah "YYYYMMDDTHHMMSSZ" jadi date.

    CATATAN PENTING: `seendate` adalah kapan GDELT MELIHAT artikel, bukan
    tanggal terbitnya. Keduanya bisa selisih sehari. Itu sebabnya dedup
    terhadap tabel `berita` tidak boleh hanya mengandalkan hash(judul+tanggal).
    """
    if not nilai:
        return None
    try:
        return datetime.strptime(nilai[:8], "%Y%m%d").date()
    except ValueError:
        return None


def ambil_dari_gdelt(
    kueri: str,
    sejak: date,
    sampai: date,
    kode_negara: str,
    maks: int = MAKS_RECORD,
    timeout: float = 30.0,
) -> list[EntriGdelt]:
    """Satu permintaan ke GDELT. Tidak menyertakan jeda — pemanggil yang atur."""
    parameter = {
        "query": kueri,
        "startdatetime": _format_waktu(sejak),
        "enddatetime": _format_waktu(sampai, akhir_hari=True),
        "mode": "artlist",
        "maxrecords": str(min(maks, MAKS_RECORD)),
        "format": "json",
        "sort": "datedesc",
    }
    respons = httpx.get(
        URL_API,
        params=parameter,
        timeout=timeout,
        headers={"User-Agent": USER_AGENT},
    )

    if respons.status_code == 429:
        raise BatasLajuGdelt(respons.text.strip()[:160])
    respons.raise_for_status()

    # Parsing defensif: GDELT membalas kueri cacat dengan HTTP 200 berisi
    # pesan TEKS. Membiarkannya jatuh sebagai JSONDecodeError akan menyembunyikan
    # pesan yang justru menjelaskan apa yang salah.
    badan = respons.text.lstrip()
    if not badan.startswith("{"):
        raise ValueError(f"GDELT membalas non-JSON: {badan[:160]}")

    artikel = respons.json().get("articles") or []

    hasil: list[EntriGdelt] = []
    for a in artikel:
        judul = (a.get("title") or "").strip()
        url = (a.get("url") or "").strip()
        domain = (a.get("domain") or "").strip().lower()
        if not judul or not url:
            continue
        if domain in DOMAIN_DILARANG:
            continue
        hasil.append(
            EntriGdelt(
                judul=judul,
                url=url,
                tanggal_terbit=_urai_seendate(a.get("seendate", "")),
                bahasa=(a.get("language") or None),
                domain=domain,
                negara_sumber=(a.get("sourcecountry") or None),
                kueri=kueri,
                kode_negara_diminta=kode_negara,
            )
        )
    return hasil


def ambil_banyak_kueri(
    kueri_list: list[tuple[str, str]],
    sejak: date,
    sampai: date,
    batas_permintaan: int = 60,
    verbose: bool = True,
) -> list[EntriGdelt]:
    """Jalankan banyak kueri berurutan dengan jeda dan pemotongan adaptif.

    `kueri_list` berisi pasangan (kode_negara, kueri).

    PEMOTONGAN RENTANG ADAPTIF, bukan buta. Kueri dijalankan sekali untuk
    seluruh rentang; rentangnya baru dibelah dua kalau hasilnya menyentuh
    plafon MAKS_RECORD, yang menandakan hasilnya terpotong. Alasannya
    terukur: kueri setahun penuh umumnya mengembalikan jauh di bawah 250,
    sehingga memotong buta per kuartal menghabiskan tujuh kali lipat
    permintaan — dan tiap permintaan berharga 6 detik.

    `batas_permintaan` adalah rem keras: satu perintah tidak boleh menembak
    API ratusan kali tanpa diminta.
    """
    terkumpul: list[EntriGdelt] = []
    dipakai = 0
    # Tumpukan pekerjaan; pemotongan menambahkan potongan baru ke sini.
    antre: list[tuple[str, str, date, date]] = [
        (kode, q, sejak, sampai) for kode, q in kueri_list
    ]

    while antre and dipakai < batas_permintaan:
        kode, q, awal, akhir = antre.pop(0)
        if dipakai > 0:
            time.sleep(JEDA_ANTAR_REQUEST)

        try:
            hasil = ambil_dari_gdelt(q, awal, akhir, kode)
            dipakai += 1
        except BatasLajuGdelt as exc:
            if verbose:
                print(f"  ! kena batas laju, tunggu {JEDA_PULIH:.0f} detik: {exc}")
            time.sleep(JEDA_PULIH)
            try:
                hasil = ambil_dari_gdelt(q, awal, akhir, kode)
                dipakai += 1
            except BatasLajuGdelt:
                # Kena lagi setelah menunggu penuh: memaksa terus hanya
                # memperpanjang cooldown. Hentikan sapuan, kembalikan yang ada.
                if verbose:
                    print(
                        f"  ! masih kena batas laju — sapuan dihentikan, "
                        f"{len(antre) + 1} kueri belum dijalankan"
                    )
                break
        except Exception as exc:  # noqa: BLE001 — satu kueri gagal tidak boleh
            # menghentikan sisanya, sama seperti pola di ambil_banyak_feed.
            dipakai += 1
            if verbose:
                print(f"  ! gagal '{q}': {type(exc).__name__}: {str(exc)[:90]}")
            continue

        terkumpul.extend(hasil)
        if verbose:
            print(f"  {kode:3} '{q[:46]:48}' {awal}..{akhir} -> {len(hasil)}")

        # Hasil menyentuh plafon = kemungkinan terpotong. Belah rentangnya.
        if len(hasil) >= MAKS_RECORD and (akhir - awal).days > 30:
            tengah = awal + (akhir - awal) / 2
            antre.insert(0, (kode, q, awal, tengah))
            antre.insert(1, (kode, q, tengah, akhir))
            if verbose:
                print(f"      (menyentuh plafon {MAKS_RECORD}, rentang dibelah)")

    if antre and verbose:
        print(
            f"\n  Batas {batas_permintaan} permintaan tercapai — "
            f"{len(antre)} kueri TIDAK dijalankan. Jalankan lagi untuk melanjutkan."
        )
    return terkumpul


if __name__ == "__main__":
    # Uji asap dengan angka yang SUDAH diketahui, bukan sekadar demo.
    # Kueri ini diverifikasi manual pada 20 Agustus 2026 dan mengembalikan
    # ~75 artikel bertanggal Oktober-Desember 2025. Kalau suatu saat angkanya
    # berubah drastis, berarti API atau korpusnya yang berubah, bukan kode ini.
    hasil = ambil_dari_gdelt(
        '"Rafale" Indonesia', date(2025, 1, 1), date(2025, 12, 31), "FRA"
    )
    tanggal = sorted(e.tanggal_terbit for e in hasil if e.tanggal_terbit)
    print(f"{len(hasil)} artikel (harapan: ~75)")
    if tanggal:
        print(f"rentang tanggal: {tanggal[0]} .. {tanggal[-1]}")
    for e in hasil[:5]:
        print(f"  [{e.tanggal_terbit}] {e.domain:24} {e.judul[:62]}")
