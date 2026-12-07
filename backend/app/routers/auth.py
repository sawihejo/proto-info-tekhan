"""Login admin (brief bagian 9).

Tidak ada endpoint registrasi: prototipe memakai satu akun yang dibuat lewat
`python -m app.seed_admin`. Membuka registrasi lewat API berarti siapa pun yang
menjangkau backend bisa membuat akun admin untuk dirinya sendiri.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import buat_token, cocok_password, pengguna_saat_ini, sesi_saat_ini
from ..database import get_db
from ..models import PercobaanLogin, User
from ..schemas import LoginIn, TokenOut

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Batas percobaan login (brief keamanan sesi, 29 September 2026): 5 kali
# gagal per username dalam jendela 15 menit menunda percobaan berikutnya.
# Dihitung per username (bukan per IP) karena panel ini dipakai dari
# jaringan kantor yang bisa berbagi IP yang sama antar banyak pemakai sah —
# membatasi per IP berisiko mengunci semua orang gara-gara satu orang lupa
# password.
BATAS_PERCOBAAN = 5
JENDELA_PERCOBAAN_MENIT = 15


def _terkunci(db: Session, username: str) -> bool:
    sejak = datetime.now() - timedelta(minutes=JENDELA_PERCOBAAN_MENIT)
    gagal = db.scalar(
        select(func.count())
        .select_from(PercobaanLogin)
        .where(
            PercobaanLogin.username == username,
            PercobaanLogin.berhasil.is_(False),
            PercobaanLogin.dicoba_pada >= sejak,
        )
    )
    return (gagal or 0) >= BATAS_PERCOBAAN


def _catat_percobaan(db: Session, username: str, berhasil: bool) -> None:
    db.add(PercobaanLogin(username=username, berhasil=berhasil))
    db.commit()


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    username = data.username.strip()

    if _terkunci(db, username):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Terlalu banyak percobaan login gagal untuk akun ini. "
                "Coba lagi dalam beberapa menit."
            ),
        )

    user = db.scalar(select(User).where(User.username == username))

    # Pesan yang sama untuk "user tidak ada" dan "password salah" — memisahkan
    # keduanya memberi tahu penebak bahwa suatu username memang terdaftar.
    if user is None or not cocok_password(data.password, user.password_hash):
        _catat_percobaan(db, username, berhasil=False)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Username atau password salah.",
        )

    _catat_percobaan(db, username, berhasil=True)
    token, kedaluwarsa = buat_token(user)
    return TokenOut(
        token=token,
        kedaluwarsa=kedaluwarsa,
        username=user.username,
        role=user.role,
    )


@router.get("/saya", response_model=TokenOut)
def sesi_saya(sesi: tuple[User, datetime] = Depends(sesi_saat_ini)):
    """Periksa sesi (dari cookie httpOnly, lihat frontend lib/sesi-server.ts)
    masih berlaku, dan kembalikan token BARU dengan masa berlaku diperpanjang.

    `awal` (waktu login pertama) dioper apa adanya ke buat_token() — bukan
    direset ke sekarang — supaya perpanjangan berulang tidak bisa membuat
    satu sesi hidup melewati BATAS_ABSOLUT_JAM peran ybs (lihat auth.py).

    Dipanggil dari frontend (lib/sesi-server.ts) tiap navigasi dan dari
    halaman /masuk; frontend WAJIB menyimpan token baru ini kembali ke
    cookie, bukan hanya membaca username/role-nya — kalau tidak, idle
    timeout tidak pernah benar-benar diperpanjang.
    """
    user, awal = sesi
    token, kedaluwarsa = buat_token(user, awal=awal)
    return TokenOut(
        token=token,
        kedaluwarsa=kedaluwarsa,
        username=user.username,
        role=user.role,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(user: User = Depends(pengguna_saat_ini), db: Session = Depends(get_db)):
    """Cabut SEMUA token yang sudah terbit untuk akun ini (menaikkan
    `versi_token`), bukan cuma menghapus cookie di satu browser.

    Prototipe ini tidak melacak sesi per perangkat, jadi "logout" dan
    "keluar dari semua perangkat" sengaja disatukan jadi satu tindakan —
    membedakannya butuh tabel sesi per perangkat yang belum ada gunanya
    untuk jumlah pemakai proyek ini.
    """
    user.versi_token += 1
    db.commit()
