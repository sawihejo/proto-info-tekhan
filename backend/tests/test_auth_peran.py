"""Tes gerbang peran (pengguna/pengelola/admin), langkah C rencana login wajib.

Berbeda dari file tes lain di folder ini (murni, tanpa database): tes di
sini sengaja lewat HTTP (fixture `klien`) melalui SQLite in-memory (fixture
`db_uji`), karena yang diuji justru perilaku end-to-end dependency FastAPI
(app/auth.py), bukan fungsi murni.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.auth import buat_token, cocok_password, hash_password

from conftest import buat_negara_idn, buat_user


def test_hash_password_bolak_balik():
    hash_ = hash_password("sandi-benar123")
    assert cocok_password("sandi-benar123", hash_)
    assert not cocok_password("sandi-salah", hash_)


def test_token_memuat_role_yang_benar(db_uji):
    user = buat_user(db_uji, "pengelola1", "pengelola")
    token, _ = buat_token(user)
    from jose import jwt

    from app.auth import ALGORITMA
    from app.config import JWT_SECRET

    muatan = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITMA])
    assert muatan["role"] == "pengelola"
    assert muatan["username"] == "pengelola1"


def _login(klien, username: str) -> str:
    res = klien.post(
        "/api/auth/login",
        json={"username": username, "password": f"{username}-sandi"},
    )
    assert res.status_code == 200, res.text
    return res.json()["token"]


def _header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_tanpa_token_endpoint_baca_ditolak_401(klien):
    res = klien.get("/api/berita")
    assert res.status_code == 401


def test_peran_pengguna_bisa_baca_tapi_tidak_bisa_tulis(klien, db_uji):
    buat_user(db_uji, "pengguna1", "pengguna")
    token = _login(klien, "pengguna1")

    assert klien.get("/api/berita", headers=_header(token)).status_code == 200

    res = klien.post(
        "/api/admin/berita",
        headers=_header(token),
        json={
            "judul": "Judul uji peran pengguna panjang cukup",
            "teks": "x" * 60,
            "nama_media": "Media Uji",
            "tier": "Media Umum",
            "negara_kode": "IDN",
            "klasifikasi_operasi": "darat",
            "bentuk": "lainnya",
        },
    )
    assert res.status_code == 403


def test_peran_pengelola_bisa_tambah_tapi_tidak_bisa_hapus(klien, db_uji):
    buat_negara_idn(db_uji)
    buat_user(db_uji, "pengelola2", "pengelola")
    token = _login(klien, "pengelola2")

    res = klien.post(
        "/api/admin/berita",
        headers=_header(token),
        json={
            "judul": "Judul uji peran pengelola panjang cukup",
            "teks": "x" * 60,
            "nama_media": "Media Uji",
            "tier": "Media Umum",
            "negara_kode": "IDN",
            "klasifikasi_operasi": "darat",
            "bentuk": "lainnya",
        },
    )
    assert res.status_code == 201, res.text
    berita_id = res.json()["id"]

    res_hapus = klien.delete(
        f"/api/admin/berita/{berita_id}", headers=_header(token)
    )
    assert res_hapus.status_code == 403


def test_peran_admin_bisa_hapus_dan_akses_akun(klien, db_uji):
    buat_negara_idn(db_uji)
    buat_user(db_uji, "pengelola3", "pengelola")
    admin = buat_user(db_uji, "admin1", "admin")
    token_pengelola = _login(klien, "pengelola3")
    token_admin = _login(klien, "admin1")

    res = klien.post(
        "/api/admin/berita",
        headers=_header(token_pengelola),
        json={
            "judul": "Judul uji peran admin hapus panjang cukup",
            "teks": "x" * 60,
            "nama_media": "Media Uji",
            "tier": "Media Umum",
            "negara_kode": "IDN",
            "klasifikasi_operasi": "darat",
            "bentuk": "lainnya",
        },
    )
    assert res.status_code == 201, res.text
    berita_id = res.json()["id"]

    assert (
        klien.delete(
            f"/api/admin/berita/{berita_id}", headers=_header(token_admin)
        ).status_code
        == 204
    )
    assert klien.get("/api/akun", headers=_header(token_admin)).status_code == 200


def test_pengelola_dan_pengguna_ditolak_akses_akun(klien, db_uji):
    buat_user(db_uji, "pengelola4", "pengelola")
    buat_user(db_uji, "pengguna4", "pengguna")
    token_pengelola = _login(klien, "pengelola4")
    token_pengguna = _login(klien, "pengguna4")

    assert (
        klien.get("/api/akun", headers=_header(token_pengelola)).status_code == 403
    )
    assert (
        klien.get("/api/akun", headers=_header(token_pengguna)).status_code == 403
    )


def test_akun_nonaktif_ditolak_401_walau_token_masih_sah(klien, db_uji):
    buat_user(db_uji, "nonaktif1", "pengguna", aktif=False)
    user_hidup = buat_user(db_uji, "hidup1", "pengguna")

    # Token sah untuk user yang SUDAH dinonaktifkan setelah token diterbitkan:
    # pengguna_saat_ini() refetch dari DB, bukan percaya isi token.
    token = buat_token(user_hidup)[0]
    user_hidup.aktif = False
    db_uji.commit()

    res = klien.get("/api/berita", headers=_header(token))
    assert res.status_code == 401


def test_admin_tidak_bisa_menonaktifkan_diri_sendiri(klien, db_uji):
    buat_user(db_uji, "admin2", "admin")
    token = _login(klien, "admin2")

    res_diri = klien.get("/api/akun", headers=_header(token))
    admin_id = next(a["id"] for a in res_diri.json() if a["username"] == "admin2")

    res = klien.patch(
        f"/api/akun/{admin_id}",
        headers=_header(token),
        json={"aktif": False},
    )
    assert res.status_code == 400

    res_role = klien.patch(
        f"/api/akun/{admin_id}",
        headers=_header(token),
        json={"role": "pengguna"},
    )
    assert res_role.status_code == 400


# ---------------------------------------------------------------------------
# Batas waktu sesi per peran + pencabutan token (brief keamanan sesi,
# 29 September 2026)
# ---------------------------------------------------------------------------


def test_batas_absolut_tidak_bisa_dilewati_walau_terus_diperpanjang(klien, db_uji):
    """Token admin (batas absolut 4 jam) yang login-nya sudah 5 jam lalu
    ditolak, walau `buat_token` dipanggil ulang seolah baru saja
    diperpanjang — membuktikan `awal` dibawa apa adanya, bukan direset."""
    admin = buat_user(db_uji, "admin_absolut", "admin")
    awal = datetime.now(timezone.utc) - timedelta(hours=5)

    token, _ = buat_token(admin, awal=awal)
    res = klien.get("/api/berita", headers=_header(token))
    assert res.status_code == 401


def test_perpanjangan_token_tidak_melewati_batas_absolut(klien, db_uji):
    """/api/auth/saya menolak SETELAH batas absolut walau dipanggil tepat di
    depan idle timeout (skenario "terus aktif tapi sudah lewat batas
    absolut")."""
    admin = buat_user(db_uji, "admin_saya", "admin")
    awal = datetime.now(timezone.utc) - timedelta(hours=3, minutes=59)

    token, _ = buat_token(admin, awal=awal)
    # Token ini masih idle-valid (idle admin 30 menit dari sekarang) DAN
    # masih dalam batas absolut (4 jam - 3j59m = 1 menit tersisa).
    res = klien.get("/api/auth/saya", headers=_header(token))
    assert res.status_code == 200

    token_baru = res.json()["token"]
    # Token BARU ini exp-nya dipotong ke batas absolut (tinggal ~1 menit),
    # bukan idle timeout penuh (30 menit) — verifikasi lewat kedaluwarsa
    # yang dikembalikan, harus jauh lebih dekat dari 30 menit ke depan.
    kedaluwarsa = datetime.fromisoformat(res.json()["kedaluwarsa"])
    sisa = kedaluwarsa - datetime.now(timezone.utc)
    assert timedelta(0) < sisa < timedelta(minutes=5)

    # Token baru itu sendiri masih sah selama belum lewat exp-nya.
    res2 = klien.get("/api/berita", headers=_header(token_baru))
    assert res2.status_code == 200


def test_logout_mencabut_token_lama(klien, db_uji):
    pengelola = buat_user(db_uji, "pengelola_logout", "pengelola")
    token = _login(klien, "pengelola_logout")

    assert klien.get("/api/berita", headers=_header(token)).status_code == 200

    res_logout = klien.post("/api/auth/logout", headers=_header(token))
    assert res_logout.status_code == 204

    # Token yang sama, diterbitkan sebelum logout, harus langsung ditolak —
    # bukan menunggu idle timeout habis.
    res = klien.get("/api/berita", headers=_header(token))
    assert res.status_code == 401


def test_ganti_password_lewat_akun_mencabut_token_lama(klien, db_uji):
    buat_user(db_uji, "admin_ganti", "admin")
    target = buat_user(db_uji, "pengelola_ganti", "pengelola")
    token_admin = _login(klien, "admin_ganti")
    token_target = _login(klien, "pengelola_ganti")

    assert (
        klien.get("/api/berita", headers=_header(token_target)).status_code == 200
    )

    res = klien.patch(
        f"/api/akun/{target.id}",
        headers=_header(token_admin),
        json={"password": "sandi-baru-panjang"},
    )
    assert res.status_code == 200

    # Token lama milik akun yang di-reset admin harus mati seketika.
    res2 = klien.get("/api/berita", headers=_header(token_target))
    assert res2.status_code == 401


def test_batas_percobaan_login_menunda_setelah_lima_kali_gagal(klien, db_uji):
    buat_user(db_uji, "percobaan1", "pengguna")

    for _ in range(5):
        res = klien.post(
            "/api/auth/login",
            json={"username": "percobaan1", "password": "salah-sekali"},
        )
        assert res.status_code == 401

    # Percobaan ke-6 (walau passwordnya BENAR) ditolak karena sudah terkunci.
    res_terkunci = klien.post(
        "/api/auth/login",
        json={"username": "percobaan1", "password": "percobaan1-sandi"},
    )
    assert res_terkunci.status_code == 429
