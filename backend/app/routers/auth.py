"""Login admin (brief bagian 9).

Tidak ada endpoint registrasi: prototipe memakai satu akun yang dibuat lewat
`python -m app.seed_admin`. Membuka registrasi lewat API berarti siapa pun yang
menjangkau backend bisa membuat akun admin untuk dirinya sendiri.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import admin_saat_ini, buat_token, cocok_password
from ..database import get_db
from ..models import User
from ..schemas import LoginIn, TokenOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == data.username.strip()))

    # Pesan yang sama untuk "user tidak ada" dan "password salah" — memisahkan
    # keduanya memberi tahu penebak bahwa suatu username memang terdaftar.
    if user is None or not cocok_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Username atau password salah.",
        )

    token, kedaluwarsa = buat_token(user)
    return TokenOut(
        token=token,
        kedaluwarsa=kedaluwarsa,
        username=user.username,
        role=user.role,
    )


@router.get("/saya", response_model=TokenOut)
def sesi_saya(user: User = Depends(admin_saat_ini)):
    """Periksa token yang tersimpan di browser masih berlaku.

    Dipakai frontend saat memuat halaman admin: token di localStorage bisa
    saja sudah kedaluwarsa sejak kunjungan terakhir, dan menampilkan panel
    lebih dulu lalu gagal di aksi pertama lebih membingungkan daripada
    langsung diarahkan ke halaman masuk.
    """
    token, kedaluwarsa = buat_token(user)
    return TokenOut(
        token=token,
        kedaluwarsa=kedaluwarsa,
        username=user.username,
        role=user.role,
    )
