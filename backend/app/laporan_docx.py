"""Ekspor laporan mingguan sebagai Word (.docx), khusus peran pengelola/admin.

KENAPA ADA, TERPISAH DARI laporan_pdf.py: PDF dimaksudkan sebagai dokumen
SIAP EDAR (final), sedangkan .docx ini dimaksudkan sebagai DRAF YANG BISA
DIKOREKSI -- isi Lampiran (Fakta/Kelebihan/Kekurangan/Perbandingan/Benefit/
Kesimpulan/Saran per matra) ditulis AI dan analis mungkin perlu mengoreksi
kalimat tertentu sebelum laporan diedarkan. Keputusan pengguna (4 Oktober
2026): berkas ini MURNI untuk dipakai sendiri oleh pengelola -- tidak ada
jalur unggah balik ke sistem. Mengedit lalu menyimpan .docx ini TIDAK
mengubah `LaporanMingguan.lampiran` di database; unduhan PDF berikutnya
tetap memakai versi yang tersimpan di sistem, bukan hasil edit Word.

Isinya mencerminkan render_pdf() (halaman Nota Dinas + Lampiran A-F) supaya
pengelola melihat draf yang sama persis dengan yang akan diedarkan sebagai
PDF, hanya mediumnya berbeda. Font "Arial" di sini TIDAK perlu dibundel
seperti di laporan_pdf.py: .docx hanya menyimpan NAMA font sebagai
referensi, Word yang membukanya nanti yang mencari font itu di mesin
pengguna -- beda dari PDF yang harus menyematkan bentuk hurufnya sendiri.
"""

from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from .laporan_pdf import (
    LABEL_MATRA,
    _ABJAD,
    _bulan_tahun,
    _kosong_default,
    label_minggu_ke,
    nomor_surat,
    tanggal_surat,
)
from .models import MATRA_VALID, LaporanMingguan

_UKURAN = Pt(12)

# Sama dengan _SURAT_* di laporan_pdf.py -- diimpor ulang di sini supaya
# kop/Kepada/Dari/Dasar/tanda tangan di .docx ini TIDAK bisa diam-diam
# berbeda dari versi PDF (satu sumber kebenaran, bukan disalin manual).
from .laporan_pdf import (  # noqa: E402  (sengaja dipisah dari blok impor di atas, lihat komentar)
    _SURAT_DARI,
    _SURAT_DASAR,
    _SURAT_JABATAN,
    _SURAT_KEPADA,
    _SURAT_KOP,
    _SURAT_KOTA,
    _SURAT_LAMPIRAN,
    _SURAT_NAMA,
    _SURAT_PANGKAT,
    _SURAT_PARAF,
)


def _siapkan_dokumen() -> Document:
    dok = Document()
    gaya = dok.styles["Normal"]
    gaya.font.name = "Arial"
    gaya.font.size = _UKURAN
    bagian = dok.sections[0]
    bagian.page_width = Cm(21)
    bagian.page_height = Cm(29.7)
    bagian.top_margin = Cm(2.2)
    bagian.bottom_margin = Cm(2)
    bagian.left_margin = Cm(2.5)
    bagian.right_margin = Cm(2.2)
    return dok


def _p(dok: Document, teks: str = "", *, bold: bool = False, tengah: bool = False, indent_cm: float = 0) -> None:
    par = dok.add_paragraph()
    if tengah:
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    else:
        par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if indent_cm:
        par.paragraph_format.left_indent = Cm(indent_cm)
    par.paragraph_format.space_after = Pt(6)
    run = par.add_run(teks)
    run.bold = bold
    run.font.name = "Arial"
    run.font.size = _UKURAN


def _daftar(dok: Document, butir: list[str], *, penanda: str, indent_cm: float) -> None:
    """Sama seperti _daftar_bersurat() di laporan_pdf.py -- tiga gaya
    penomoran (huruf_titik/angka_titik/angka_kurung), diduplikasi di sini
    (bukan dipanggil ulang) karena ReportLab Paragraph dan python-docx
    Paragraph adalah dua tipe objek berbeda total, tidak ada fungsi
    pembangun teks yang bisa dipakai bersama secara aman."""
    for i, teks in enumerate(butir):
        if penanda == "huruf_titik":
            label = f"{_ABJAD[i]}."
        elif penanda == "angka_titik":
            label = f"{i + 1}."
        else:
            label = f"{i + 1})"
        _p(dok, f"{label} {teks}", indent_cm=indent_cm)


def _blok_ttd(dok: Document, tgl) -> None:
    if tgl is not None:
        _p(dok, f"{_SURAT_KOTA}, {_bulan_tahun(tgl)}", tengah=True, indent_cm=8)
    _p(dok, _SURAT_JABATAN, tengah=True, indent_cm=8)
    for _ in range(3):
        _p(dok, "")
    _p(dok, _SURAT_NAMA, tengah=True, indent_cm=8)
    _p(dok, _SURAT_PANGKAT, tengah=True, indent_cm=8)
    _p(dok, "")
    _p(dok, "Paraf:")
    for nama in _SURAT_PARAF:
        _p(dok, f"{nama} : ____________________", indent_cm=1)


def _halaman_nota_dinas(dok: Document, label_periode: str, tgl) -> None:
    for baris in _SURAT_KOP:
        _p(dok, baris, bold=True, tengah=True)
    _p(dok, "")
    _p(dok, "NOTA DINAS", bold=True, tengah=True)
    _p(dok, f"NOMOR : {nomor_surat(tgl).replace('&nbsp;', ' ')}", tengah=True)
    _p(dok, "")
    _p(dok, f"Kepada : {_SURAT_KEPADA}")
    _p(dok, f"Dari    : {_SURAT_DARI}")
    _p(dok, f"Hal     : Laporan Analisis Intelijen Teknologi Pertahanan {label_periode}")
    _p(dok, "")
    _p(dok, "1. Dasar:")
    for dasar in _SURAT_DASAR:
        _p(dok, f"- {dasar}", indent_cm=1)
    _p(
        dok,
        "2. Sehubungan dasar di atas, dengan hormat dilaporkan hasil analisis "
        f"intelijen teknologi pertahanan {label_periode} sebagaimana dalam lampiran.",
    )
    _p(dok, "3. Demikian mohon menjadikan periksa.")
    _p(dok, "")
    _blok_ttd(dok, tgl)


def _kepala_lampiran(dok: Document, tgl) -> None:
    _p(dok, _SURAT_LAMPIRAN)
    _p(dok, f"Nomor  : {nomor_surat(tgl).replace('&nbsp;', ' ')}")
    _p(dok, f"Tanggal : {_bulan_tahun(tgl)}")
    _p(dok, "")


def _bagian_matra(dok: Document, huruf_bagian: str, matra: str, entri: dict) -> None:
    label = LABEL_MATRA[matra]
    _p(dok, f"{huruf_bagian}. Teknologi Pertahanan {label}", bold=True)

    if entri.get("topik") is None:
        _p(
            dok,
            entri.get("catatan_status")
            or "Tidak terdapat perkembangan menonjol pada periode ini.",
            indent_cm=1,
        )
        return

    if entri.get("status") == "gagal":
        _p(
            dok,
            f"Topik unggulan minggu ini: {entri['topik']}. Analisis belum "
            "tersusun karena kegagalan proses AI "
            f"({entri.get('catatan_status') or 'tidak diketahui'}).",
            indent_cm=1,
        )
        return

    _p(dok, "1. Fakta", indent_cm=1)
    _daftar(dok, entri.get("fakta") or [], penanda="huruf_titik", indent_cm=2)

    _p(dok, "2. Analisis", indent_cm=1)
    _p(dok, "a. Kelebihan", indent_cm=2)
    _daftar(dok, entri.get("kelebihan") or [], penanda="angka_kurung", indent_cm=3)
    _p(dok, "b. Kekurangan/Keterbatasan", indent_cm=2)
    _daftar(dok, entri.get("kekurangan") or [], penanda="angka_kurung", indent_cm=3)
    _p(dok, "c. Perbandingan dengan Alutsista yang Dimiliki Indonesia", indent_cm=2)
    _daftar(dok, entri.get("perbandingan") or [], penanda="angka_kurung", indent_cm=3)
    _p(dok, "d. Benefit/Keunggulan Apabila Dimiliki Indonesia", indent_cm=2)
    _daftar(dok, entri.get("benefit") or [], penanda="angka_kurung", indent_cm=3)


def _isi_laporan(dok: Document, laporan: LaporanMingguan, label_periode: str) -> None:
    per_matra: dict = (laporan.lampiran or {}).get("per_matra", {})

    _p(dok, "HASIL ANALISIS INTELIJEN TEKNOLOGI PERTAHANAN", bold=True, tengah=True)
    _p(dok, label_periode.upper(), bold=True, tengah=True)
    _p(dok, "")

    _p(dok, "A. Pendahuluan", bold=True)
    _p(
        dok,
        "1. Perkembangan teknologi pertahanan menunjukkan kemajuan yang "
        "semakin pesat, ditandai dengan munculnya berbagai inovasi pada "
        "sistem dan alutsista yang mendukung peningkatan kemampuan "
        "pertahanan darat, laut, dan udara.",
        indent_cm=1,
    )
    _p(
        dok,
        f"2. Pada {label_periode}, perkembangan teknologi pertahanan yang "
        "menjadi perhatian meliputi:",
        indent_cm=1,
    )
    topik_ada = [
        (LABEL_MATRA[m], per_matra.get(m, {}).get("topik"))
        for m in MATRA_VALID
        if per_matra.get(m, {}).get("topik")
    ]
    if topik_ada:
        for i, (label, topik) in enumerate(topik_ada):
            _p(dok, f"{_ABJAD[i]}. {topik} ({label}).", indent_cm=2)
    else:
        _p(dok, "Tidak ada topik unggulan yang teridentifikasi pada periode ini.", indent_cm=2)
    _p(
        dok,
        "3. Analisis ini disusun untuk memberikan gambaran singkat mengenai "
        "perkembangan teknologi pertahanan dan potensi implikasinya "
        "terhadap kepentingan pertahanan nasional.",
        indent_cm=1,
    )

    huruf_bagian = ["B", "C", "D"]
    for i, matra in enumerate(MATRA_VALID):
        entri = per_matra.get(matra) or _kosong_default()
        _bagian_matra(dok, huruf_bagian[i], matra, entri)

    _p(dok, "E. Kesimpulan", bold=True)
    kesimpulan = [
        per_matra.get(m, {}).get("kesimpulan")
        for m in MATRA_VALID
        if per_matra.get(m, {}).get("kesimpulan")
    ]
    if kesimpulan:
        _daftar(dok, kesimpulan, penanda="angka_titik", indent_cm=1)
    else:
        _p(dok, "Tidak ada simpulan yang bisa disusun pada periode ini.", indent_cm=1)

    _p(dok, "F. Saran", bold=True)
    saran = [
        per_matra.get(m, {}).get("saran")
        for m in MATRA_VALID
        if per_matra.get(m, {}).get("saran")
    ]
    if saran:
        _daftar(dok, saran, penanda="angka_titik", indent_cm=1)
    else:
        _p(dok, "Tidak ada saran yang bisa disusun pada periode ini.", indent_cm=1)


def render_docx(laporan: LaporanMingguan) -> bytes:
    """Bangun .docx yang isinya mencerminkan render_pdf() (Nota Dinas +
    Lampiran A-F), untuk diunduh dan dikoreksi manual oleh pengelola/admin.

    MURNI sekali unduh: tidak ada jalur baca balik berkas ini ke sistem.
    `laporan.lampiran` boleh None, sama seperti render_pdf() -- tetap
    dirender dengan seluruh matra berkata "belum disusun".
    """
    label_periode = label_minggu_ke(laporan.periode_mulai)
    tgl = tanggal_surat(laporan.periode_selesai)

    dok = _siapkan_dokumen()
    _halaman_nota_dinas(dok, label_periode, tgl)
    dok.add_page_break()
    _kepala_lampiran(dok, tgl)
    _isi_laporan(dok, laporan, label_periode)
    _p(dok, "")
    _blok_ttd(dok, None)

    buffer = BytesIO()
    dok.save(buffer)
    return buffer.getvalue()
