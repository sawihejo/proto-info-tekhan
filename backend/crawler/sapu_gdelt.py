"""Sapuan GDELT: kueri -> tabel `kandidat_berita`.

Menyimpan PETUNJUK, bukan berita. Lihat docstring KandidatBerita di
app/models.py untuk alasan tabelnya dipisah dari `berita`.
"""

from __future__ import annotations

from datetime import date, datetime
from urllib.parse import urlparse, urlunparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Berita, KandidatBerita

from .dedup import hash_dedup
from .fetcher_gdelt import DOMAIN_DILARANG, ambil_banyak_kueri
from .filter_negara import cocok_negara
from .kueri_gdelt import semua_kueri

# Parameter pelacak yang dibuang saat mengkanonikkan URL. GDELT mengembalikan
# tautan artikel yang sama dengan penanda kampanye berbeda tergantung agregator
# mana yang melihatnya — tanpa dibuang, satu artikel bisa masuk lima kali.
PARAM_PELACAK = (
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "amp",
)


def kanonik_url(url: str) -> str:
    """Bentuk URL yang dipakai untuk membandingkan, bukan untuk dibuka."""
    u = urlparse(url.strip())
    host = (u.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]

    kueri = "&".join(
        bagian
        for bagian in u.query.split("&")
        if bagian and bagian.split("=")[0].lower() not in PARAM_PELACAK
    )
    jalur = u.path.rstrip("/") or "/"
    return urlunparse(("https", host, jalur, "", kueri, ""))[:500]


def sapu(
    db: Session,
    kode_negara: list[str] | None = None,
    sejak: date = date(2025, 1, 1),
    sampai: date | None = None,
    batas_permintaan: int = 60,
    verbose: bool = True,
    sumber: str = "api",
    berkas_per_hari: int = 12,
) -> dict[str, int]:
    """Jalankan sapuan dan simpan kandidat baru.

    `sumber` memilih jalur pengambilan, dan keduanya sengaja dipertahankan:

    - "api"     DOC API 2.0. Bisa menargetkan negara lewat kueri kata kunci,
                tapi rentan batas laju (lihat fetcher_gdelt_csv.py untuk
                pengukurannya). Cocok untuk sapuan sangat kecil dan jarang.
    - "csv"     Berkas GKG statis. Tidak ada batas laju sama sekali, tapi
                penemuannya tak terarah — `kode_negara` diabaikan karena
                tidak ada kueri untuk ditargetkan; penyaringan negara terjadi
                setelah judul didapat, lewat filter_negara.py.

    Selebihnya identik: keduanya menghasilkan EntriGdelt, dan seluruh logika
    dedup, penjaga domain, serta penulisan kandidat di bawah ini tidak tahu
    (dan tidak perlu tahu) jalur mana yang dipakai.
    """
    sampai = sampai or date.today()

    if sumber == "csv":
        from .fetcher_gdelt_csv import ambil_rentang

        if kode_negara and verbose:
            print(
                "  catatan: --negara diabaikan pada jalur csv "
                "(penemuan tak terarah, negara disaring setelah judul didapat)"
            )
        entri = ambil_rentang(sejak, sampai, per_hari=berkas_per_hari, verbose=verbose)
    elif sumber == "api":
        kueri_list = semua_kueri(kode_negara)

        if verbose:
            print(
                f"Sapuan GDELT: {len(kueri_list)} kueri, {sejak}..{sampai}, "
                f"jeda 6 detik antar-permintaan (~{len(kueri_list) * 6 // 60} menit)"
            )

        entri = ambil_banyak_kueri(
            kueri_list, sejak, sampai, batas_permintaan=batas_permintaan, verbose=verbose
        )
    else:
        raise ValueError(f"sumber tidak dikenal: {sumber!r} (pilih 'api' atau 'csv')")

    stat = {
        "diambil": len(entri),
        "duplikat_kandidat": 0,
        "sudah_jadi_berita": 0,
        "disimpan": 0,
        "tanpa_konfirmasi_negara": 0,
        "domain_ditolak": 0,
    }

    # Dimuat sekali untuk seluruh batch, bukan query per entri: sapuan bisa
    # mengembalikan ratusan entri dan pola per-baris berarti ratusan
    # round-trip untuk satu perintah.
    url_berita = {
        kanonik_url(u) for (u,) in db.execute(select(Berita.url)) if u and u != "#"
    }
    hash_berita = {h for (h,) in db.execute(select(Berita.hash_dedup))}
    url_kandidat = {u for (u,) in db.execute(select(KandidatBerita.url_kanonik))}

    for e in entri:
        # Penjaga KEDUA untuk domain terlarang.
        #
        # ambil_dari_gdelt() sudah membuangnya di titik pengambilan, jadi baris
        # ini terlihat mubazir — dan memang mubazir selama sapu() dipanggil
        # lewat jalur itu saja. Tetap dipasang karena yang dijaga di sini
        # keputusan etis, bukan sekadar kebersihan data: satu-satunya cara
        # memastikan domain seperti Janes tidak pernah tersimpan sebagai
        # petunjuk adalah tidak menggantungkannya pada urutan pemanggilan.
        if e.domain.lower() in DOMAIN_DILARANG:
            stat["domain_ditolak"] += 1
            continue

        kanonik = kanonik_url(e.url)
        if kanonik in url_kandidat:
            stat["duplikat_kandidat"] += 1
            continue

        # Dedup terhadap `berita` diperiksa DUA ARAH, dan itu perlu.
        #
        # `seendate` dari GDELT adalah kapan artikel TERLIHAT, bukan kapan
        # terbit — bisa selisih sehari dari tanggal yang diberikan RSS.
        # Akibatnya hash(judul + tanggal) untuk artikel yang sama bisa
        # berbeda antara jalur GDELT dan jalur RSS. Pemeriksaan URL yang
        # menangkap kasus itu; pemeriksaan hash yang menangkap artikel sama
        # yang disindikasikan ulang di URL berbeda.
        if kanonik in url_berita or hash_dedup(e.judul, e.tanggal_terbit) in hash_berita:
            stat["sudah_jadi_berita"] += 1
            db.add(_baris(e, kanonik, status="duplikat"))
            url_kandidat.add(kanonik)
            continue

        baris = _baris(e, kanonik)
        if baris.kode_negara_terkonfirmasi is None:
            stat["tanpa_konfirmasi_negara"] += 1

        db.add(baris)
        url_kandidat.add(kanonik)
        stat["disimpan"] += 1

    db.commit()
    return stat


def _baris(e, kanonik: str, status: str = "baru") -> KandidatBerita:
    # Pencocokan negara dilakukan atas JUDUL saja, teks dikosongkan — memang
    # tidak ada teks yang bisa dipakai. Efek sampingnya disengaja: aturan
    # "entitas wajib didampingi kata kunci negara" nyaris selalu gugur pada
    # judul, sehingga praktis hanya PLATFORM dan NEGARA yang bisa lolos di
    # sini. Untuk sinyal selemah judul, gagal ke arah konservatif memang yang
    # diinginkan.
    cocokan = cocok_negara(e.judul, "")
    terkonfirmasi = None
    pemicu = None
    if cocokan:
        # Prioritaskan negara yang memang dicari kueri ini; kalau tidak ada,
        # pakai kecocokan pertama supaya informasinya tidak hilang.
        kode = (
            e.kode_negara_diminta
            if e.kode_negara_diminta in cocokan
            else next(iter(cocokan))
        )
        terkonfirmasi = kode
        pemicu = " | ".join(f"{k}: {', '.join(v)}" for k, v in cocokan.items())

    return KandidatBerita(
        judul=e.judul,
        url=e.url,
        url_kanonik=kanonik,
        domain=e.domain,
        tanggal_terbit=e.tanggal_terbit,
        bahasa=e.bahasa,
        negara_sumber=e.negara_sumber,
        kueri=e.kueri,
        kode_negara_diminta=e.kode_negara_diminta,
        kode_negara_terkonfirmasi=terkonfirmasi,
        pemicu=pemicu,
        status=status,
        ditemukan_pada=datetime.now(),
    )
