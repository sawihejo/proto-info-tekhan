"""Buat atau ubah akun (pengguna/pengelola/admin).

    python -m app.seed_admin                                 # admin bawaan
    python -m app.seed_admin --username satrio --password "..." --role admin
    python -m app.seed_admin --username kabid --password "..." --role pengguna

Sengaja skrip CLI, bukan endpoint, untuk akun ADMIN PERTAMA: kalau pembuatan
admin bisa dilakukan lewat HTTP tanpa admin yang sudah ada, siapa pun yang
menjangkau backend bisa membuat admin untuk dirinya sendiri. Brief bagian 9
juga menegaskan tidak ada flow registrasi mandiri. Setelah admin pertama ada,
akun lain (peran apa pun) bisa dibuat lewat halaman Kelola Akun
(/api/akun, hanya admin) tanpa perlu akses terminal ini lagi — skrip ini
tetap berguna untuk akun demo dan untuk memulihkan akses kalau semua admin
tidak sengaja dinonaktifkan.

Dijalankan ulang atas username yang sama akan MENGGANTI passwordnya (dan
perannya) — itu sekaligus jalur reset password untuk prototipe ini.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from .auth import hash_password
from .database import SessionLocal, buat_semua_tabel
from .models import ROLE_VALID, User

# Kredensial bawaan prototipe. Sama dengan yang dulu tertulis di frontend,
# supaya alur demo yang sudah biasa dipakai tidak berubah — bedanya sekarang
# password-nya benar-benar di-hash bcrypt di database, bukan dibandingkan
# sebagai teks biasa di dalam JavaScript yang bisa dibaca siapa saja.
USERNAME_BAWAAN = "admin"
PASSWORD_BAWAAN = "pussiber2026"
ROLE_BAWAAN = "admin"


def main() -> int:
    p = argparse.ArgumentParser(description="Buat/ubah akun pengguna/pengelola/admin.")
    p.add_argument("--username", default=USERNAME_BAWAAN)
    p.add_argument("--password", default=PASSWORD_BAWAAN)
    p.add_argument(
        "--role",
        default=ROLE_BAWAAN,
        choices=ROLE_VALID,
        help=f"Salah satu dari {ROLE_VALID}.",
    )
    arg = p.parse_args()

    if len(arg.password) < 8:
        print("Password minimal 8 karakter.", file=sys.stderr)
        return 1

    buat_semua_tabel()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == arg.username))
        baru = user is None
        if user is None:
            user = User(username=arg.username, role=arg.role)
            db.add(user)
        user.password_hash = hash_password(arg.password)
        user.role = arg.role
        # Rerun juga mengaktifkan kembali akun yang sempat dinonaktifkan
        # lewat halaman Kelola Akun — konsisten dengan sifat skrip ini
        # sebagai jalur pemulihan akses darurat.
        user.aktif = True
        db.commit()

    print(
        f"Akun '{arg.username}' (peran {arg.role}) "
        f"{'dibuat' if baru else 'diperbarui'}. "
        "Password tersimpan sebagai hash bcrypt."
    )
    if arg.username == USERNAME_BAWAAN and arg.password == PASSWORD_BAWAAN:
        print(
            "\nPERINGATAN: password masih nilai bawaan yang tertulis di kode "
            "sumber.\nSebelum dipakai di luar mesin pengembangan, ganti dengan:"
            f"\n  python -m app.seed_admin --username {arg.username} "
            '--password "..." --role admin'
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
