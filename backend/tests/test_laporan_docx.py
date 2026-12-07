"""Tes untuk ekspor Word (.docx) draf lampiran laporan mingguan.

Smoke test: .docx valid ter-render dan memuat judul tiap bagian, BUKAN
kecocokan tata letak piksel (itu urusan Word, bukan kode kita). Role-gating
endpoint-nya (pengelola/admin saja) diuji lewat HTTP, pola sama dengan
test_auth_peran.py.
"""

from __future__ import annotations

import io
from datetime import date

from docx import Document

from app.laporan_docx import render_docx
from app.models import LaporanMingguan

from conftest import buat_user


def _laporan_contoh() -> LaporanMingguan:
    return LaporanMingguan(
        periode_mulai=date(2026, 9, 14),
        periode_selesai=date(2026, 9, 20),
        jumlah_berita=1,
        top_alutsista=[],
        per_matra={},
        per_kategori_tambahan={},
        lampiran={
            "status": "selesai",
            "catatan_status": None,
            "dibuat_pada": "2026-09-21T08:00:00",
            "model_versi": "ollama:qwen3:8b",
            "per_matra": {
                "darat": {
                    "topik": "AMPV", "jumlah_berita": 1,
                    "fakta": ["Dari sumber terbuka X, AMPV adalah kendaraan lapis baja."],
                    "kelebihan": ["Modular.", "Andal."],
                    "kekurangan": ["Mahal.", "Lambat."],
                    "perbandingan": ["Belum ada padanan operasional TNI."],
                    "benefit": ["Meningkatkan mobilitas TNI AD."],
                    "kesimpulan": "AMPV penting bagi modernisasi armada.",
                    "saran": "Kaji lanjutan.",
                    "status": "selesai", "catatan_status": None,
                },
                "laut": {
                    "topik": None, "jumlah_berita": 0, "fakta": [], "kelebihan": [],
                    "kekurangan": [], "perbandingan": [], "benefit": [],
                    "kesimpulan": None, "saran": None, "status": "selesai",
                    "catatan_status": "tidak terdapat perkembangan menonjol pada periode ini",
                },
                "udara": {
                    "topik": None, "jumlah_berita": 0, "fakta": [], "kelebihan": [],
                    "kekurangan": [], "perbandingan": [], "benefit": [],
                    "kesimpulan": None, "saran": None, "status": "selesai",
                    "catatan_status": "tidak terdapat perkembangan menonjol pada periode ini",
                },
            },
        },
    )


class TestRenderDocx:
    def test_menghasilkan_docx_valid(self):
        data = render_docx(_laporan_contoh())
        assert data.startswith(b"PK\x03\x04")  # format ZIP (OOXML)
        assert len(data) > 1000

    def test_memuat_judul_tiap_bagian(self):
        data = render_docx(_laporan_contoh())
        dok = Document(io.BytesIO(data))
        teks = "\n".join(p.text for p in dok.paragraphs)
        for penanda in (
            "NOTA DINAS",
            "HASIL ANALISIS INTELIJEN TEKNOLOGI PERTAHANAN",
            "A. Pendahuluan",
            "B. Teknologi Pertahanan Darat",
            "E. Kesimpulan",
            "F. Saran",
        ):
            assert penanda in teks, f"'{penanda}' tidak ditemukan di .docx"

    def test_isi_fakta_dan_saran_ikut_termuat(self):
        data = render_docx(_laporan_contoh())
        dok = Document(io.BytesIO(data))
        teks = "\n".join(p.text for p in dok.paragraphs)
        assert "AMPV adalah kendaraan lapis baja" in teks
        assert "Kaji lanjutan." in teks

    def test_lampiran_none_tidak_gagal(self):
        laporan = _laporan_contoh()
        laporan.lampiran = None
        data = render_docx(laporan)
        assert data.startswith(b"PK\x03\x04")


class TestGerbangPeranDocx:
    """Endpoint /docx HARUS dibatasi pengelola/admin, beda dari /pdf yang
    terbuka untuk semua pengguna login -- lihat docstring routers/mingguan.py."""

    def test_pengguna_biasa_ditolak_403(self, klien, db_uji):
        buat_user(db_uji, "pengguna1", "pengguna")
        res = klien.post(
            "/api/auth/login",
            json={"username": "pengguna1", "password": "pengguna1-sandi"},
        )
        assert res.status_code == 200, res.text
        token = res.json()["token"]

        res = klien.get(
            "/api/mingguan/2026-09-14/docx",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 403

    def test_tanpa_login_ditolak_401(self, klien):
        res = klien.get("/api/mingguan/2026-09-14/docx")
        assert res.status_code == 401
