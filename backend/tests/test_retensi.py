"""Tes retensi data (brief keamanan sesi & retensi data, 29 September 2026).

Sama seperti test_auth_peran.py: sengaja memakai database (SQLite in-memory,
fixture `db_uji` dari conftest.py) karena yang diuji perilaku baca-tulis
sungguhan atas beberapa tabel sekaligus, bukan fungsi murni.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from app.models import Berita, KandidatBerita, Klasifikasi, LogCrawl
from crawler.retensi import jalankan

from conftest import buat_negara_idn, buat_user


def _buat_berita(
    db,
    *,
    kunci: str,
    umur_hari: int,
    relevan: bool = True,
    status_ai: str = "selesai",
    dikoreksi_oleh: int | None = None,
) -> Berita:
    """Berita + Klasifikasi satu baris, umur dihitung dari `tanggal_terbit`."""
    tanggal = date.today() - timedelta(days=umur_hari)
    berita = Berita(
        judul=f"Judul uji retensi {kunci}",
        url=f"https://contoh.test/{kunci}",
        tanggal_terbit=tanggal,
        tanggal_crawl=datetime.now() - timedelta(days=umur_hari),
        teks_mentah="Teks mentah artikel uji retensi, cukup panjang.",
        hash_dedup=kunci,
        asal_input="crawler",
        status_ai=status_ai,
    )
    db.add(berita)
    db.flush()
    db.add(
        Klasifikasi(
            berita_id=berita.id,
            matra="darat",
            confidence_score=0.9,
            relevan=relevan,
            dikoreksi_oleh=dikoreksi_oleh,
        )
    )
    db.commit()
    db.refresh(berita)
    return berita


def test_arsipkan_berita_relevan_yang_sudah_setahun_lebih(db_uji):
    tua = _buat_berita(db_uji, kunci="tua-relevan", umur_hari=400)
    baru = _buat_berita(db_uji, kunci="baru-relevan", umur_hari=10)

    ringkasan = jalankan(db_uji, terapkan=False, verbose=False)
    assert ringkasan["teks_berita_diarsipkan"] == 1

    jalankan(db_uji, terapkan=True, verbose=False)
    db_uji.refresh(tua)
    db_uji.refresh(baru)
    assert tua.teks_mentah is None
    assert tua.teks_diarsipkan_pada is not None
    assert baru.teks_mentah is not None
    assert baru.teks_diarsipkan_pada is None


def test_berita_terkoreksi_manusia_tidak_pernah_diarsipkan(db_uji):
    admin = buat_user(db_uji, "admin_retensi", "admin")
    terkoreksi = _buat_berita(
        db_uji, kunci="terkoreksi", umur_hari=500, dikoreksi_oleh=admin.id
    )

    jalankan(db_uji, terapkan=True, verbose=False)
    db_uji.refresh(terkoreksi)
    assert terkoreksi.teks_mentah is not None
    assert terkoreksi.teks_diarsipkan_pada is None


def test_berita_tidak_relevan_diarsipkan_lebih_cepat(db_uji):
    lama = _buat_berita(
        db_uji, kunci="tidak-relevan-lama", umur_hari=100, relevan=False
    )
    baru = _buat_berita(
        db_uji, kunci="tidak-relevan-baru", umur_hari=30, relevan=False
    )

    jalankan(db_uji, terapkan=True, verbose=False)
    db_uji.refresh(lama)
    db_uji.refresh(baru)
    assert lama.teks_mentah is None
    assert baru.teks_mentah is not None


def test_berita_belum_diproses_ai_tidak_disentuh(db_uji):
    """status_ai='menunggu' tanpa Klasifikasi sama sekali — walau umurnya
    tua, mengosongkan teksnya berarti pemrosesan AI tidak akan pernah bisa
    jalan."""
    berita = Berita(
        judul="Judul uji retensi belum diproses",
        url="https://contoh.test/menunggu",
        tanggal_terbit=date.today() - timedelta(days=500),
        tanggal_crawl=datetime.now() - timedelta(days=500),
        teks_mentah="Teks mentah, belum pernah disentuh AI.",
        hash_dedup="menunggu-lama",
        asal_input="crawler",
        status_ai="menunggu",
    )
    db_uji.add(berita)
    db_uji.commit()

    jalankan(db_uji, terapkan=True, verbose=False)
    db_uji.refresh(berita)
    assert berita.teks_mentah is not None


def test_hapus_kandidat_dan_log_basi(db_uji):
    ditolak_lama = KandidatBerita(
        judul="Kandidat ditolak lama",
        url="https://contoh.test/k1",
        url_kanonik="https://contoh.test/k1",
        domain="contoh.test",
        kueri="uji",
        kode_negara_diminta="IDN",
        status="ditolak",
        ditemukan_pada=datetime.now() - timedelta(days=100),
    )
    baru_lama = KandidatBerita(
        judul="Kandidat baru lama",
        url="https://contoh.test/k2",
        url_kanonik="https://contoh.test/k2",
        domain="contoh.test",
        kueri="uji",
        kode_negara_diminta="IDN",
        status="baru",
        ditemukan_pada=datetime.now() - timedelta(days=200),
    )
    baru_segar = KandidatBerita(
        judul="Kandidat baru segar",
        url="https://contoh.test/k3",
        url_kanonik="https://contoh.test/k3",
        domain="contoh.test",
        kueri="uji",
        kode_negara_diminta="IDN",
        status="baru",
        ditemukan_pada=datetime.now() - timedelta(days=10),
    )
    dipromosikan_lama = KandidatBerita(
        judul="Kandidat dipromosikan lama",
        url="https://contoh.test/k4",
        url_kanonik="https://contoh.test/k4",
        domain="contoh.test",
        kueri="uji",
        kode_negara_diminta="IDN",
        status="dipromosikan",
        ditemukan_pada=datetime.now() - timedelta(days=400),
    )
    log_lama = LogCrawl(
        nama_job="ingest_rss",
        dimulai=datetime.now() - timedelta(days=800),
        berhasil=True,
    )
    log_baru = LogCrawl(
        nama_job="ingest_rss",
        dimulai=datetime.now() - timedelta(days=10),
        berhasil=True,
    )
    db_uji.add_all(
        [ditolak_lama, baru_lama, baru_segar, dipromosikan_lama, log_lama, log_baru]
    )
    db_uji.commit()

    ringkasan = jalankan(db_uji, terapkan=True, verbose=False)
    assert ringkasan["kandidat_ditolak_dihapus"] == 1
    assert ringkasan["kandidat_baru_dihapus"] == 1
    assert ringkasan["log_crawl_dihapus"] == 1

    from sqlalchemy import select

    sisa_kandidat = {
        k.status for k in db_uji.scalars(select(KandidatBerita))
    }
    assert sisa_kandidat == {"baru", "dipromosikan"}  # baru_segar + dipromosikan_lama
    assert db_uji.scalars(select(LogCrawl)).all() == [log_baru]


def test_mode_uji_coba_tidak_menulis_apa_pun(db_uji):
    tua = _buat_berita(db_uji, kunci="uji-coba", umur_hari=400)

    jalankan(db_uji, terapkan=False, verbose=False)
    db_uji.refresh(tua)
    assert tua.teks_mentah is not None
    assert tua.teks_diarsipkan_pada is None


def test_proses_ulang_ditolak_untuk_berita_terarsip(klien, db_uji):
    buat_negara_idn(db_uji)
    buat_user(db_uji, "pengelola_retensi", "pengelola")
    token = klien.post(
        "/api/auth/login",
        json={"username": "pengelola_retensi", "password": "pengelola_retensi-sandi"},
    ).json()["token"]

    berita = _buat_berita(db_uji, kunci="arsip-proses-ulang", umur_hari=400)
    jalankan(db_uji, terapkan=True, verbose=False)
    db_uji.refresh(berita)
    assert berita.teks_diarsipkan_pada is not None

    res = klien.post(
        f"/api/admin/berita/{berita.id}/proses-ulang",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 409
