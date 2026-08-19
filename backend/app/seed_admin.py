"""Buat atau ubah akun admin.

    python -m app.seed_admin                       # pakai nilai default
    python -m app.seed_admin --username satrio --password "..."

Sengaja skrip CLI, bukan endpoint: kalau pembuatan akun bisa dilakukan lewat
HTTP, siapa pun yang menjangkau backend bisa membuat admin untuk dirinya
sendiri. Brief bagian 9 juga menegaskan tidak ada flow registrasi mandiri.

Dijalankan ulang atas username yang sama akan MENGGANTI passwordnya — itu
sekaligus jalur reset password untuk prototipe ini.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from .auth import hash_password
from .database import SessionLocal, buat_semua_tabel
from .models import User

# Kredensial bawaan prototipe. Sama dengan yang dulu tertulis di frontend,
# supaya alur demo yang sudah biasa dipakai tidak berubah — bedanya sekarang
# password-nya benar-benar di-hash bcrypt di database, bukan dibandingkan
# sebagai teks biasa di dalam JavaScript yang bisa dibaca siapa saja.
USERNAME_BAWAAN = "admin"
PASSWORD_BAWAAN = "pussiber2026"


def main() -> int:
    p = argparse.ArgumentParser(description="Buat/ubah akun admin.")
    p.add_argument("--username", default=USERNAME_BAWAAN)
    p.add_argument("--password", default=PASSWORD_BAWAAN)
    arg = p.parse_args()

    if len(arg.password) < 8:
        print("Password minimal 8 karakter.", file=sys.stderr)
        return 1

    buat_semua_tabel()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == arg.username))
        baru = user is None
        if user is None:
            user = User(username=arg.username, role="admin")
            db.add(user)
        user.password_hash = hash_password(arg.password)
        user.role = "admin"
        db.commit()

    print(
        f"Akun admin '{arg.username}' {'dibuat' if baru else 'diperbarui'}. "
        "Password tersimpan sebagai hash bcrypt."
    )
    if arg.password == PASSWORD_BAWAAN:
        print(
            "\nPERINGATAN: password masih nilai bawaan yang tertulis di kode "
            "sumber.\nSebelum dipakai di luar mesin pengembangan, ganti dengan:"
            f"\n  python -m app.seed_admin --username {arg.username} "
            '--password "..."'
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
