"""Tes /api/berita/jumlah: angka total TERSIMPAN, tidak ikut batas baris /berita.

Lewat HTTP + SQLite in-memory seperti test_auth_peran.py, karena yang dijaga
adalah kontrak endpoint (rute tidak bentrok dengan /berita/{id}, filter sama
dengan /berita), bukan fungsi murni.
"""

from __future__ import annotations

from datetime import date

from conftest import buat_user


def _login(klien, username: str) -> dict[str, str]:
    res = klien.post(
        "/api/auth/login",
        json={"username": username, "password": f"{username}-sandi"},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


def _isi_berita(db, jumlah: int, tanggal: date, asal: str = "crawler", mulai: int = 0):
    from app.models import Berita, Klasifikasi

    for i in range(mulai, mulai + jumlah):
        b = Berita(
            judul=f"Berita uji {i}",
            url=f"https://contoh.test/{i}",
            tanggal_terbit=tanggal,
            hash_dedup=f"hash-{i}",
            asal_input=asal,
            status_ai="selesai",
        )
        b.klasifikasi = Klasifikasi(matra="darat", confidence_score=0.9, relevan=True)
        db.add(b)
    db.commit()


def test_jumlah_tanpa_token_ditolak(klien):
    assert klien.get("/api/berita/jumlah").status_code == 401


def test_jumlah_tidak_terpotong_batas_dan_menghormati_filter(klien, db_uji):
    buat_user(db_uji, "pengguna1", "pengguna")
    _isi_berita(db_uji, 5, date(2026, 3, 2))
    _isi_berita(db_uji, 2, date(2026, 3, 3), asal="admin_input", mulai=5)
    _isi_berita(db_uji, 4, date(2025, 1, 6), mulai=7)
    header = _login(klien, "pengguna1")

    # Daftar dipotong batas=3, tetapi jumlah tetap total tersimpan.
    daftar = klien.get("/api/berita?batas=3", headers=header).json()
    assert len(daftar) == 3

    semua = klien.get("/api/berita/jumlah", headers=header)
    assert semua.status_code == 200
    assert semua.json() == {"jumlah": 11, "per_asal": {"crawler": 9, "admin_input": 2}}

    minggu = klien.get(
        "/api/berita/jumlah?dari=2026-03-02&sampai=2026-03-08", headers=header
    ).json()
    assert minggu == {"jumlah": 7, "per_asal": {"crawler": 5, "admin_input": 2}}


def test_jumlah_tidak_menghitung_berita_belum_selesai_atau_tidak_relevan(klien, db_uji):
    from app.models import Berita, Klasifikasi

    buat_user(db_uji, "pengguna1", "pengguna")
    _isi_berita(db_uji, 1, date(2026, 3, 2))
    antre = Berita(
        judul="Antre", url="https://contoh.test/antre", tanggal_terbit=date(2026, 3, 2),
        hash_dedup="hash-antre", status_ai="menunggu",
    )
    antre.klasifikasi = Klasifikasi(matra="darat", confidence_score=0.9, relevan=True)
    tak_relevan = Berita(
        judul="Tak relevan", url="https://contoh.test/tr", tanggal_terbit=date(2026, 3, 2),
        hash_dedup="hash-tr", status_ai="selesai",
    )
    tak_relevan.klasifikasi = Klasifikasi(matra="darat", confidence_score=0.9, relevan=False)
    db_uji.add_all([antre, tak_relevan])
    db_uji.commit()

    header = _login(klien, "pengguna1")
    assert klien.get("/api/berita/jumlah", headers=header).json()["jumlah"] == 1
