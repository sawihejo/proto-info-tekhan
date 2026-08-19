"""Autentikasi admin: hash password + JWT (brief bagian 9).

KENAPA `bcrypt` LANGSUNG, BUKAN `passlib`
Brief menyebut "passlib/bcrypt". Yang dipakai di sini bcrypt langsung, karena
passlib 1.7.4 (rilis terakhir, 2020) membaca `bcrypt.__about__.__version__`
yang sudah dihapus sejak bcrypt 4.1 — pada bcrypt 5.0 yang terpasang di sini,
`CryptContext.hash()` gagal total, bukan sekadar memunculkan peringatan.
API bcrypt sendiri hanya dua fungsi, jadi lapisan passlib tidak memberi apa pun
selain satu titik kerusakan tambahan.

CAKUPAN YANG SENGAJA TIDAK DIBUAT
Tidak ada refresh token, blacklist, atau rotasi kunci. Prototipe ini punya satu
akun admin (brief bagian 9) dan token berumur pendek; menambah mekanisme itu
berarti menulis kode yang tidak pernah diuji dalam pemakaian nyata.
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
UMUR_TOKEN_JAM = 12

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


def buat_token(user: User) -> tuple[str, datetime]:
    kedaluwarsa = datetime.now(timezone.utc) + timedelta(hours=UMUR_TOKEN_JAM)
    token = jwt.encode(
        {
            "sub": str(user.id),
            "username": user.username,
            "role": user.role,
            "exp": kedaluwarsa,
        },
        _rahasia(),
        algorithm=ALGORITMA,
    )
    return token, kedaluwarsa


def admin_saat_ini(
    kredensial: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Dependency untuk seluruh endpoint tulis. Menolak kalau token tidak sah.

    User diambil ulang dari database, tidak dipercaya dari isi token: kalau
    akun dihapus atau perannya diturunkan, token yang sudah terlanjur terbit
    harus langsung kehilangan akses — bukan tetap berlaku sampai kedaluwarsa.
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
    if user is None or user.role != "admin":
        raise tolak
    return user
