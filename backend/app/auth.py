"""Autentikasi admin: hash password + JWT (brief bagian 9).

KENAPA `bcrypt` LANGSUNG, BUKAN `passlib`
Brief menyebut "passlib/bcrypt". Yang dipakai di sini bcrypt langsung, karena
passlib 1.7.4 (rilis terakhir, 2020) membaca `bcrypt.__about__.__version__`
yang sudah dihapus sejak bcrypt 4.1 — pada bcrypt 5.0 yang terpasang di sini,
`CryptContext.hash()` gagal total, bukan sekadar memunculkan peringatan.
API bcrypt sendiri hanya dua fungsi, jadi lapisan passlib tidak memberi apa pun
selain satu titik kerusakan tambahan.

BATAS WAKTU SESI PER PERAN (brief keamanan sesi, 29 September 2026)
Makin besar hak suatu peran, makin pendek sesinya boleh bertahan — dan makin
cepat sesi itu mati kalau ditinggal diam. Dua batas dipakai sekaligus:

- IDLE: umur SATU token. Token baru diterbitkan tiap navigasi lewat
  `/api/auth/saya` (routers/auth.py::sesi_saya), jadi selama pemakai masih
  aktif, sesi terus diperpanjang tanpa perlu login ulang.
- ABSOLUT: sejak `awal` (waktu login PERTAMA, klaim `awal` di token, dibawa
  apa adanya tiap kali token diperbarui — BUKAN direset ke "sekarang").
  Begini token yang terus diperpanjang tetap wajib mati pada waktunya,
  bukan bisa hidup selamanya asal pemakai rajin membuka halaman.

`buat_token()` mengambil nilai TERKECIL dari dua batas itu sebagai `exp`
token — jwt.decode() (dipakai `_verifikasi()` di bawah) sudah menolak token
kedaluwarsa dengan sendirinya, jadi tidak perlu pengecekan `awal` terpisah
di jalur baca token.

PENCABUTAN TOKEN (`users.versi_token`)
Dua batas waktu di atas tidak cukup untuk "matikan SEKARANG JUGA" (logout,
ganti password, akun dinonaktifkan admin) — token yang sudah terbit tetap
sah sampai `exp` walau cookie-nya sudah dihapus di browser. `versi_token`
menutup celah itu: dimasukkan ke klaim token saat diterbitkan, dicocokkan
ke baris User yang SAMA yang sudah direfetch dari DB tiap request (lihat
komentar `pengguna_saat_ini` lama di bawah) — beda satu angka saja berarti
token itu diterbitkan SEBELUM peristiwa yang menaikkannya, jadi ditolak.

CAKUPAN YANG SENGAJA TIDAK DIBUAT
Tidak ada refresh token terpisah (satu token dipakai sekaligus untuk baca dan
untuk diperpanjang) atau rotasi kunci penandatanganan. Prototipe ini berjalan
dengan jumlah akun kecil; menambah mekanisme itu berarti menulis kode yang
tidak pernah diuji dalam pemakaian nyata.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .database import get_db
from .models import User

ALGORITMA = "HS256"

# Idle timeout: umur satu token (menentukan seberapa lama diam sebelum
# otomatis keluar). Batas absolut: umur maksimum SATU SESI sejak login
# pertama, walau terus diperpanjang. Admin paling ketat karena hak paling
# besar; pengguna (peran baca-saja, biasanya atasan yang melihat dashboard)
# paling longgar karena dampak sesi bocor paling kecil.
IDLE_TIMEOUT_JAM: dict[str, float] = {
    "pengguna": 8,
    "pengelola": 2,
    "admin": 0.5,
}
BATAS_ABSOLUT_JAM: dict[str, float] = {
    "pengguna": 12,
    "pengelola": 8,
    "admin": 4,
}

# auto_error=False supaya permintaan tanpa header Authorization kita tangani
# sendiri dengan pesan berbahasa Indonesia yang konsisten dengan sisa API,
# bukan pesan bawaan FastAPI.
_bearer = HTTPBearer(auto_error=False)


def _rahasia() -> str:
    """Kunci penandatangan JWT — gagal keras kalau belum disetel.

    Sengaja mengangkat error, bukan memakai nilai cadangan: kunci default yang
    diam-diam dipakai berarti token buatan siapa pun bisa lolos, dan tidak ada
    yang akan sadar sampai sistem dipakai sungguhan.
    """
    if not config.JWT_SECRET or config.JWT_SECRET.startswith("ganti-dengan"):
        raise RuntimeError(
            "JWT_SECRET belum disetel di backend/.env. "
            "Buat nilai acak, mis. `python -c \"import secrets; "
            'print(secrets.token_urlsafe(48))"`.'
        )
    return config.JWT_SECRET


def hash_password(password: str) -> str:
    # bcrypt memotong diam-diam di 72 byte; dibuat eksplisit supaya password
    # panjang tidak menghasilkan hash yang mengejutkan.
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def cocok_password(password: str, hash_tersimpan: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode()[:72], hash_tersimpan.encode())
    except ValueError:
        # Hash rusak/bukan format bcrypt — perlakukan sebagai gagal, bukan 500.
        return False


def buat_token(user: User, awal: datetime | None = None) -> tuple[str, datetime]:
    """Terbitkan token baru untuk `user`.

    `awal` adalah waktu login PERTAMA sesi ini. Diisi None saat login
    sungguhan (awal := sekarang). Saat token diperpanjang (routers/auth.py
    ::sesi_saya), pemanggil mengoper `awal` yang diambil dari token LAMA —
    supaya batas absolut dihitung dari login pertama, bukan direset tiap
    perpanjangan.
    """
    sekarang = datetime.now(timezone.utc)
    awal = awal or sekarang

    idle_sampai = sekarang + timedelta(hours=IDLE_TIMEOUT_JAM[user.role])
    batas_absolut = awal + timedelta(hours=BATAS_ABSOLUT_JAM[user.role])
    # Ambil yang lebih dulu tercapai: token tidak pernah melewati batas
    # absolut walau idle timeout-nya sendiri belum habis.
    kedaluwarsa = min(idle_sampai, batas_absolut)

    token = jwt.encode(
        {
            "sub": str(user.id),
            "username": user.username,
            "role": user.role,
            "awal": awal.timestamp(),
            "versi_token": user.versi_token,
            "exp": kedaluwarsa,
        },
        _rahasia(),
        algorithm=ALGORITMA,
    )
    return token, kedaluwarsa


def _verifikasi(
    kredensial: HTTPAuthorizationCredentials | None, db: Session
) -> tuple[User, dict]:
    """Inti pemeriksaan token, dipakai pengguna_saat_ini() dan sesi_saat_ini().

    Menolak (401) kalau: tidak ada token, token rusak/kedaluwarsa (termasuk
    lewat batas absolut, karena `exp` sudah dipotong ke batas itu saat
    diterbitkan — lihat buat_token()), akun tidak ditemukan/nonaktif, ATAU
    `versi_token` di token tidak cocok lagi dengan baris User (logout/ganti
    password/dinonaktifkan setelah token ini terbit).
    """
    tolak = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sesi tidak sah atau sudah berakhir. Silakan masuk kembali.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if kredensial is None:
        raise tolak

    try:
        muatan = jwt.decode(
            kredensial.credentials, _rahasia(), algorithms=[ALGORITMA]
        )
        user_id = int(muatan["sub"])
    except (JWTError, KeyError, ValueError):
        raise tolak from None

    user = db.get(User, user_id)
    if user is None or not user.aktif:
        raise tolak
    if muatan.get("versi_token", 0) != user.versi_token:
        raise tolak
    return user, muatan


def pengguna_saat_ini(
    kredensial: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Dependency dasar: token sah DAN akun masih aktif. Tanpa syarat peran.

    Dipakai langsung oleh endpoint yang cukup mensyaratkan "sudah login",
    dan jadi fondasi butuh_peran() di bawah untuk endpoint yang mensyaratkan
    peran tertentu.

    User diambil ulang dari database, tidak dipercaya dari isi token: kalau
    akun dinonaktifkan atau perannya diturunkan, token yang sudah terlanjur
    terbit harus langsung kehilangan akses, bukan tetap berlaku sampai
    kedaluwarsa.
    """
    user, _ = _verifikasi(kredensial, db)
    return user


def sesi_saat_ini(
    kredensial: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> tuple[User, datetime]:
    """Seperti pengguna_saat_ini(), PLUS waktu login pertama sesi ini.

    Dipakai HANYA oleh routers/auth.py::sesi_saya, satu-satunya pemanggil
    yang perlu mengoper `awal` apa adanya ke buat_token() saat memperpanjang
    token — endpoint lain cukup pengguna_saat_ini().
    """
    user, muatan = _verifikasi(kredensial, db)
    awal_ts = muatan.get("awal")
    awal = (
        datetime.fromtimestamp(awal_ts, tz=timezone.utc)
        if awal_ts is not None
        else datetime.now(timezone.utc)
    )
    return user, awal


def butuh_peran(*peran: str):
    """Factory dependency: hanya lolos kalau peran user termasuk `peran`.

    Sengaja mengembalikan 403 (bukan 401) saat token SAH tapi perannya tidak
    cukup: 401 berarti "silakan masuk lagi" dan di frontend memicu sesi
    dibuang, padahal sesinya baik-baik saja dan yang kurang cuma haknya.
    Frontend membedakan keduanya lewat GalatApi.status (lib/api-admin.ts).
    """

    def pemeriksa(user: User = Depends(pengguna_saat_ini)) -> User:
        if user.role not in peran:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Peran akun Anda tidak punya akses ke tindakan ini.",
            )
        return user

    return pemeriksa
