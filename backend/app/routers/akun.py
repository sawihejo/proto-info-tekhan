"""Manajemen akun (peran admin saja).

Login wajib mensyaratkan cara membuat akun selain lewat CLI seed_admin.py:
begitu pengguna biasa (atasan) dan pengelola ikut butuh login, admin perlu
bisa menambah akun baru tanpa akses terminal ke server.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import butuh_peran, hash_password
from ..database import get_db
from ..models import ROLE_VALID, User
from ..schemas import AkunBuatIn, AkunOut, AkunUbahIn

router = APIRouter(
    prefix="/api/akun",
    tags=["akun"],
    dependencies=[Depends(butuh_peran("admin"))],
)


def _validasi_role(role: str) -> None:
    if role not in ROLE_VALID:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Peran harus salah satu dari {ROLE_VALID}.",
        )


@router.get("", response_model=list[AkunOut])
def daftar_akun(db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.username)).all()


@router.post("", response_model=AkunOut, status_code=status.HTTP_201_CREATED)
def buat_akun(data: AkunBuatIn, db: Session = Depends(get_db)):
    _validasi_role(data.role)

    ada = db.scalar(select(User).where(User.username == data.username.strip()))
    if ada is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username sudah dipakai.",
        )

    user = User(
        username=data.username.strip(),
        password_hash=hash_password(data.password),
        role=data.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=AkunOut)
def ubah_akun(
    user_id: int,
    data: AkunUbahIn,
    db: Session = Depends(get_db),
    admin: User = Depends(butuh_peran("admin")),
):
    """Ubah peran/status aktif/password satu akun.

    Admin tidak boleh menonaktifkan atau menurunkan perannya SENDIRI: kalau
    diizinkan, satu-satunya admin yang sedang login bisa mengunci dirinya
    keluar dari sistem tanpa jalan kembali selain akses terminal ke server
    (python -m app.seed_admin). Endpoint lain di router ini tidak perlu
    tahu identitas pemanggil, jadi hanya endpoint ini yang mengambil
    dependency admin secara eksplisit selain gerbang router di atas.
    """
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")

    menyunting_diri_sendiri = user.id == admin.id
    if data.role is not None:
        _validasi_role(data.role)
        if menyunting_diri_sendiri and data.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Anda tidak bisa menurunkan peran akun Anda sendiri.",
            )
        if data.role != user.role:
            user.role = data.role
            # Peran berubah -> token lama (kalau ada yang masih dipakai)
            # dicabut, bukan menunggu idle timeout. Lihat versi_token di
            # models.py dan auth.py::_verifikasi.
            user.versi_token += 1

    if data.aktif is not None:
        if menyunting_diri_sendiri and not data.aktif:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Anda tidak bisa menonaktifkan akun Anda sendiri.",
            )
        user.aktif = data.aktif
        # Dinonaktifkan pun sudah ditolak pengguna_saat_ini() lewat
        # `user.aktif`, tapi versi_token ikut dinaikkan supaya kalau akun
        # ini diaktifkan lagi nanti, token dari sebelum penonaktifan tidak
        # ikut hidup lagi.
        if not data.aktif:
            user.versi_token += 1

    if data.password is not None:
        user.password_hash = hash_password(data.password)
        # Password baru berarti pemilik akun bermaksud mengganti kredensial
        # yang mungkin bocor — token lama (dibuat dengan password lama)
        # harus mati seketika, bukan tetap sah sampai idle timeout habis.
        user.versi_token += 1

    db.commit()
    db.refresh(user)
    return user
