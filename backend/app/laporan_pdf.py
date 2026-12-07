"""Render PDF laporan mingguan: halaman Nota Dinas + lampiran "Hasil
Analisis Intelijen Teknologi Pertahanan" per matra (Darat/Laut/Udara),
struktur Fakta/Analisis/Kesimpulan/Saran. Tata letak meniru contoh.pdf.

Nomor agenda surat dan tanggal (hari) sengaja dibiarkan kosong: keduanya
baru ada saat TU meregistrasi surat. Identitas pejabat ada di konstanta
_SURAT_* di bawah dan harus diperbarui bila pejabat berganti.

Dirender saat diunduh (GET /api/mingguan/{periode}/pdf), TIDAK disimpan
sebagai berkas: satu-satunya sumber kebenaran tetap
`LaporanMingguan.lampiran` (JSON), PDF hanya presentasinya.

Dipisah dari crawler/laporan_mingguan.py (yang menyusun ISI) supaya modul
presentasi ini boleh diimpor tanpa ikut menyeret dependensi Ollama/AI.
"""

from __future__ import annotations

from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .models import MATRA_VALID, LaporanMingguan

# Font: Arial diminta atasan, tapi Arial sendiri font berlisensi Microsoft
# (tidak boleh dibundel ulang di repo/server). Liberation Sans dipakai
# sebagai gantinya -- metrik lebar hurufnya SENGAJA dibuat identik dengan
# Arial (proyek Red Hat, supaya dokumen .doc/.rtf lama tetap presisi tata
# letaknya saat font Arial tidak tersedia), jadi visualnya nyaris tidak
# terbedakan, dan berlisensi SIL OFL yang bebas dipakai ulang (lihat
# app/fonts/LICENSE_LIBERATION.txt). Cakupan Unicode-nya juga luas
# (Latin Extended, Cyrillic, Yunani, dst) -- perlu untuk nama tempat asing
# seperti "Lielvārde" (Latvia), yang tercetak kotak hitam di Helvetica
# bawaan ReportLab. DIBUNDEL di repo ini (bukan bergantung pada font
# sistem) supaya render sama persis di mesin pengembangan (Windows) maupun
# server deploy (kemungkinan Linux, yang belum tentu punya Arial).
_FONT_DIR = Path(__file__).resolve().parent / "fonts"
_FONT_TERDAFTAR = False


def _pastikan_font_terdaftar() -> None:
    global _FONT_TERDAFTAR
    if _FONT_TERDAFTAR:
        return
    pdfmetrics.registerFont(TTFont("Arial", str(_FONT_DIR / "LiberationSans-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("Arial-Bold", str(_FONT_DIR / "LiberationSans-Bold.ttf")))
    _FONT_TERDAFTAR = True


LABEL_MATRA = {"darat": "Darat", "laut": "Laut", "udara": "Udara"}

_NAMA_BULAN = {
    1: "Januari", 2: "Februari", 3: "Maret", 4: "April", 5: "Mei", 6: "Juni",
    7: "Juli", 8: "Agustus", 9: "September", 10: "Oktober", 11: "November",
    12: "Desember",
}
_ABJAD = "abcdefghijklmnopqrstuvwxyz"
_ROMAWI = {
    1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII",
    9: "IX", 10: "X", 11: "XI", 12: "XII",
}

_SURAT_KOP = (
    "BADAN INFORMASI DAN KOMUNIKASI INTELIJEN PERTAHANAN",
    "PUSAT SIBER DAN INTELIJEN TEKNOLOGI PERTAHANAN",
)
_SURAT_KEPADA = "Yth. Ka BIK Intelhan Kemhan"
_SURAT_DARI = "Kapus Siber Inteltekhan BIK Intelhan Kemhan"
_SURAT_DASAR = (
    "Peraturan Menteri Pertahanan Nomor 30 Tahun 2025 tentang Organisasi dan "
    "Tata Kerja Kementerian Pertahanan.",
)
_SURAT_KOTA = "Jakarta"
_SURAT_JABATAN = "Kepala Pusat Siber dan Inteltekhan,"
_SURAT_NAMA = "Laode Muhamad Aries, S.E., M.Sc."
_SURAT_PANGKAT = "Brigadir Jenderal TNI"
_SURAT_PARAF = ("Kabid Kamsiberhan", "Kabid Opssiberhan", "Kabid Inteltekhan", "Kasubbag TU")
_SURAT_KODE = "PUSSIBERINTELTEKHAN"
_SURAT_LAMPIRAN = "Lampiran Nota Dinas Kapus Siber Inteltekhan BIK Intelhan Kemhan"

# Ruang kosong untuk diisi tangan oleh TU; spasi biasa dilebur ReportLab.
_KOSONG = "&nbsp;" * 10


def tanggal_surat(periode_selesai: date) -> date:
    """Surat dianggap dibuat Senin setelah periode berakhir, hari yang sama
    dengan job laporan_mingguan di scheduler."""
    return periode_selesai + timedelta(days=1)


def nomor_surat(tgl: date) -> str:
    return f"R/ND/{_KOSONG}/{_ROMAWI[tgl.month]}/{tgl.year}/ {_SURAT_KODE}"


def _bulan_tahun(tgl: date) -> str:
    return f"{_NAMA_BULAN[tgl.month]} {tgl.year}"


def label_minggu_ke(periode_mulai: date) -> str:
    """"minggu ke-N bulan <Bulan> <Tahun>" dari Senin awal periode.

    ASUMSI: N dihitung dari tanggal Senin itu sendiri, minggu ke-N = urutan
    kelompok 7 hari dalam bulan tempat tanggal itu jatuh (hari 1-7 = minggu
    ke-1, 8-14 = ke-2, dst). Ini heuristik yang paling umum dipakai laporan
    internal, TAPI belum tentu identik dengan konvensi penomoran minggu
    instansi ini -- perlu dikonfirmasi ke atasan dan disesuaikan di sini
    bila ternyata beda.
    """
    minggu_ke = (periode_mulai.day - 1) // 7 + 1
    return f"minggu ke-{minggu_ke} bulan {_NAMA_BULAN[periode_mulai.month]} {periode_mulai.year}"


def _stylesheet() -> dict[str, ParagraphStyle]:
    dasar = getSampleStyleSheet()
    # Arial 12 diminta atasan -- diterapkan SERAGAM ke seluruh gaya
    # (termasuk judul dan heading bagian): dokumen dinas konvensional
    # membedakan judul/heading lewat BOLD, bukan lewat ukuran huruf beda,
    # sama seperti contoh.pdf yang seluruh teksnya satu ukuran.
    UKURAN = 12
    LEADING = 17
    gaya: dict[str, ParagraphStyle] = {
        "isi": ParagraphStyle(
            "isi", parent=dasar["Normal"], fontName="Arial", fontSize=UKURAN,
            leading=LEADING, alignment=TA_JUSTIFY, spaceAfter=8,
        ),
        "isi_indent": ParagraphStyle(
            "isi_indent", parent=dasar["Normal"], fontName="Arial",
            fontSize=UKURAN, leading=LEADING, alignment=TA_JUSTIFY, leftIndent=14,
            spaceAfter=4,
        ),
        "isi_indent2": ParagraphStyle(
            "isi_indent2", parent=dasar["Normal"], fontName="Arial",
            fontSize=UKURAN, leading=LEADING, alignment=TA_JUSTIFY, leftIndent=28,
            spaceAfter=4,
        ),
        "isi_indent3": ParagraphStyle(
            "isi_indent3", parent=dasar["Normal"], fontName="Arial",
            fontSize=UKURAN, leading=LEADING, alignment=TA_JUSTIFY, leftIndent=42,
            spaceAfter=4,
        ),
        "judul_lampiran": ParagraphStyle(
            "judul_lampiran", parent=dasar["Normal"], fontName="Arial-Bold",
            fontSize=UKURAN, leading=LEADING, alignment=1, spaceAfter=2,
        ),
        "subjudul_lampiran": ParagraphStyle(
            "subjudul_lampiran", parent=dasar["Normal"], fontName="Arial-Bold",
            fontSize=UKURAN, leading=LEADING, alignment=1, spaceAfter=16,
        ),
        "heading_bagian": ParagraphStyle(
            "heading_bagian", parent=dasar["Normal"], fontName="Arial-Bold",
            fontSize=UKURAN, leading=LEADING, spaceBefore=12, spaceAfter=6,
        ),
        "kop": ParagraphStyle(
            "kop", parent=dasar["Normal"], fontName="Arial-Bold", fontSize=UKURAN,
            leading=LEADING, alignment=TA_CENTER,
        ),
        "tengah": ParagraphStyle(
            "tengah", parent=dasar["Normal"], fontName="Arial", fontSize=UKURAN,
            leading=LEADING, alignment=TA_CENTER,
        ),
        "sel": ParagraphStyle(
            "sel", parent=dasar["Normal"], fontName="Arial", fontSize=UKURAN,
            leading=LEADING,
        ),
        "butir": ParagraphStyle(
            "butir", parent=dasar["Normal"], fontName="Arial", fontSize=UKURAN,
            leading=LEADING, alignment=TA_JUSTIFY, leftIndent=1 * cm,
            bulletIndent=0, bulletFontName="Arial", bulletFontSize=UKURAN,
            spaceAfter=10,
        ),
        "butir_dasar": ParagraphStyle(
            "butir_dasar", parent=dasar["Normal"], fontName="Arial", fontSize=UKURAN,
            leading=LEADING, alignment=TA_JUSTIFY, leftIndent=2 * cm,
            bulletIndent=1 * cm, bulletFontName="Arial", bulletFontSize=UKURAN,
            spaceAfter=10,
        ),
        "ttd": ParagraphStyle(
            "ttd", parent=dasar["Normal"], fontName="Arial", fontSize=UKURAN,
            leading=LEADING, alignment=TA_CENTER, leftIndent=8 * cm,
        ),
        "kecil": ParagraphStyle(
            "kecil", parent=dasar["Normal"], fontName="Arial", fontSize=10,
            leading=13,
        ),
    }
    return gaya


def _tabel_rata(baris: list[list], lebar: list[float], gaya_sel: ParagraphStyle) -> Table:
    """Tabel tanpa garis untuk baris "Label : isi", kolom kosong pertama
    dipakai sebagai indentasi karena Table tidak punya leftIndent."""
    sel = [[Paragraph(str(k), gaya_sel) if k != "" else "" for k in b] for b in baris]
    tabel = Table(sel, colWidths=lebar, hAlign="LEFT")
    tabel.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return tabel


def _blok_ttd(elemen: list, gaya: dict, tgl: date | None) -> None:
    blok: list = []
    if tgl is not None:
        blok.append(Paragraph(f"{_SURAT_KOTA},{_KOSONG}{_bulan_tahun(tgl)}", gaya["ttd"]))
    blok.append(Paragraph(_SURAT_JABATAN, gaya["ttd"]))
    blok.append(Spacer(1, 2.4 * cm))
    blok.append(Paragraph(_SURAT_NAMA, gaya["ttd"]))
    blok.append(Paragraph(_SURAT_PANGKAT, gaya["ttd"]))
    blok.append(Spacer(1, 0.5 * cm))
    blok.append(_tabel_rata([["", "Paraf:", "", ""]], [9 * cm, 4 * cm, 0.4 * cm, 1 * cm], gaya["kecil"]))
    blok.append(
        _tabel_rata(
            [["", nama, ":", ""] for nama in _SURAT_PARAF],
            [9.4 * cm, 3.6 * cm, 0.4 * cm, 1 * cm],
            gaya["kecil"],
        )
    )
    elemen.append(KeepTogether(blok))


def _halaman_nota_dinas(elemen: list, gaya: dict, label_periode: str, tgl: date) -> None:
    for baris in _SURAT_KOP:
        elemen.append(Paragraph(baris, gaya["kop"]))
    elemen.append(Spacer(1, 1 * cm))
    elemen.append(Paragraph("NOTA DINAS", gaya["tengah"]))
    elemen.append(Paragraph(f"NOMOR : {nomor_surat(tgl)}", gaya["tengah"]))
    elemen.append(Spacer(1, 0.8 * cm))

    elemen.append(
        _tabel_rata(
            [
                ["", "Kepada", ":", _SURAT_KEPADA],
                ["", "Dari", ":", _SURAT_DARI],
                [
                    "", "Hal", ":",
                    f"Laporan Analisis Intelijen Teknologi Pertahanan<br/>{label_periode}",
                ],
            ],
            [2.2 * cm, 2.1 * cm, 0.4 * cm, 11.3 * cm],
            gaya["sel"],
        )
    )
    elemen.append(Spacer(1, 0.6 * cm))

    elemen.append(Paragraph("Dasar:", gaya["butir"], bulletText="1."))
    for dasar in _SURAT_DASAR:
        elemen.append(Paragraph(dasar, gaya["butir_dasar"], bulletText="-"))
    elemen.append(
        Paragraph(
            "Sehubungan dasar di atas, dengan hormat dilaporkan hasil analisis "
            f"intelijen teknologi pertahanan {label_periode} sebagaimana dalam "
            "lampiran.",
            gaya["butir"],
            bulletText="2.",
        )
    )
    elemen.append(Paragraph("Demikian mohon menjadikan periksa.", gaya["butir"], bulletText="3."))
    elemen.append(Spacer(1, 1.2 * cm))
    _blok_ttd(elemen, gaya, tgl)


def _kepala_lampiran(elemen: list, gaya: dict, tgl: date) -> None:
    elemen.append(
        _tabel_rata(
            [
                ["", _SURAT_LAMPIRAN, "", ""],
                ["", "Nomor", ":", nomor_surat(tgl)],
                ["", "Tanggal", ":", f"{_KOSONG}{_bulan_tahun(tgl)}"],
            ],
            [5.3 * cm, 1.9 * cm, 0.4 * cm, 8.4 * cm],
            gaya["kecil"],
        )
    )
    # Baris pertama melebar melewati kolom "Nomor"; SPAN menjaga ia satu baris.
    elemen[-1].setStyle(TableStyle([("SPAN", (1, 0), (3, 0))]))
    elemen.append(Spacer(1, 0.6 * cm))


def _daftar_bersurat(
    elemen: list, butir: list[str], gaya: ParagraphStyle, penanda: str = "angka_kurung"
) -> None:
    """Cetak daftar butir bernomor, tiap butir satu Paragraph -- ReportLab
    tidak punya <ol>/<li> native yang mewarisi gaya kustom, jadi penomoran
    ditulis manual per baris.

    `penanda` meniru TIGA gaya berbeda yang dipakai contoh.pdf tergantung
    level (BUKAN satu gaya seragam seperti versi sebelumnya):
    - "huruf_titik": a. b. c.  -- dipakai butir Fakta dan daftar topik di
      Pendahuluan (dua-duanya level sama dengan "a. Kelebihan" dkk).
    - "angka_titik": 1. 2. 3.  -- dipakai Kesimpulan & Saran, level sama
      dengan "1. Fakta"/"2. Analisis".
    - "angka_kurung": 1) 2) 3) -- HANYA untuk butir di dalam Kelebihan/
      Kekurangan/Perbandingan/Benefit, satu-satunya tempat contoh.pdf
      memakai gaya kurung.
    """
    for i, teks in enumerate(butir):
        if penanda == "huruf_titik":
            label = f"{_ABJAD[i]}."
        elif penanda == "angka_titik":
            label = f"{i + 1}."
        else:
            label = f"{i + 1})"
        elemen.append(Paragraph(f"{label} {teks}", gaya))


def _kosong_default() -> dict:
    return {
        "topik": None, "jumlah_berita": 0, "fakta": [], "kelebihan": [],
        "kekurangan": [], "perbandingan": [], "benefit": [], "kesimpulan": None,
        "saran": None, "status": "selesai", "catatan_status": "lampiran belum disusun",
    }


def _bagian_matra(elemen: list, gaya: dict, huruf_bagian: str, matra: str, entri: dict) -> None:
    label = LABEL_MATRA[matra]
    elemen.append(
        Paragraph(f"{huruf_bagian}. Teknologi Pertahanan {label}", gaya["heading_bagian"])
    )

    if entri.get("topik") is None:
        elemen.append(
            Paragraph(
                entri.get("catatan_status")
                or "Tidak terdapat perkembangan menonjol pada periode ini.",
                gaya["isi_indent"],
            )
        )
        return

    if entri.get("status") == "gagal":
        elemen.append(
            Paragraph(
                f"Topik unggulan minggu ini: {entri['topik']}. Analisis belum "
                "tersusun karena kegagalan proses AI "
                f"({entri.get('catatan_status') or 'tidak diketahui'}).",
                gaya["isi_indent"],
            )
        )
        return

    elemen.append(Paragraph("1. Fakta", gaya["isi_indent"]))
    _daftar_bersurat(elemen, entri.get("fakta") or [], gaya["isi_indent2"], penanda="huruf_titik")

    elemen.append(Paragraph("2. Analisis", gaya["isi_indent"]))
    elemen.append(Paragraph("a. Kelebihan", gaya["isi_indent2"]))
    _daftar_bersurat(elemen, entri.get("kelebihan") or [], gaya["isi_indent3"])
    elemen.append(Paragraph("b. Kekurangan/Keterbatasan", gaya["isi_indent2"]))
    _daftar_bersurat(elemen, entri.get("kekurangan") or [], gaya["isi_indent3"])
    elemen.append(
        Paragraph("c. Perbandingan dengan Alutsista yang Dimiliki Indonesia", gaya["isi_indent2"])
    )
    _daftar_bersurat(elemen, entri.get("perbandingan") or [], gaya["isi_indent3"])
    elemen.append(
        Paragraph("d. Benefit/Keunggulan Apabila Dimiliki Indonesia", gaya["isi_indent2"])
    )
    _daftar_bersurat(elemen, entri.get("benefit") or [], gaya["isi_indent3"])


def _isi_laporan(elemen: list, gaya: dict, laporan: LaporanMingguan, label_periode: str) -> None:
    per_matra: dict = (laporan.lampiran or {}).get("per_matra", {})

    elemen.append(Paragraph("HASIL ANALISIS INTELIJEN TEKNOLOGI PERTAHANAN", gaya["judul_lampiran"]))
    elemen.append(Paragraph(label_periode.upper(), gaya["subjudul_lampiran"]))

    elemen.append(Paragraph("A. Pendahuluan", gaya["heading_bagian"]))
    elemen.append(
        Paragraph(
            "1. Perkembangan teknologi pertahanan menunjukkan kemajuan yang "
            "semakin pesat, ditandai dengan munculnya berbagai inovasi pada "
            "sistem dan alutsista yang mendukung peningkatan kemampuan "
            "pertahanan darat, laut, dan udara.",
            gaya["isi_indent"],
        )
    )
    elemen.append(
        Paragraph(
            f"2. Pada {label_periode}, perkembangan teknologi pertahanan yang "
            "menjadi perhatian meliputi:",
            gaya["isi_indent"],
        )
    )
    topik_ada = [
        (LABEL_MATRA[m], per_matra.get(m, {}).get("topik"))
        for m in MATRA_VALID
        if per_matra.get(m, {}).get("topik")
    ]
    if topik_ada:
        for i, (label, topik) in enumerate(topik_ada):
            elemen.append(Paragraph(f"{_ABJAD[i]}. {topik} ({label}).", gaya["isi_indent2"]))
    else:
        elemen.append(
            Paragraph(
                "Tidak ada topik unggulan yang teridentifikasi pada periode ini.",
                gaya["isi_indent2"],
            )
        )
    elemen.append(
        Paragraph(
            "3. Analisis ini disusun untuk memberikan gambaran singkat "
            "mengenai perkembangan teknologi pertahanan dan potensi "
            "implikasinya terhadap kepentingan pertahanan nasional.",
            gaya["isi_indent"],
        )
    )

    huruf_bagian = ["B", "C", "D"]
    for i, matra in enumerate(MATRA_VALID):
        entri = per_matra.get(matra) or _kosong_default()
        _bagian_matra(elemen, gaya, huruf_bagian[i], matra, entri)

    elemen.append(Paragraph("E. Kesimpulan", gaya["heading_bagian"]))
    kesimpulan = [
        per_matra.get(m, {}).get("kesimpulan")
        for m in MATRA_VALID
        if per_matra.get(m, {}).get("kesimpulan")
    ]
    if kesimpulan:
        _daftar_bersurat(elemen, kesimpulan, gaya["isi_indent"], penanda="angka_titik")
    else:
        elemen.append(
            Paragraph("Tidak ada simpulan yang bisa disusun pada periode ini.", gaya["isi_indent"])
        )

    elemen.append(Paragraph("F. Saran", gaya["heading_bagian"]))
    saran = [
        per_matra.get(m, {}).get("saran")
        for m in MATRA_VALID
        if per_matra.get(m, {}).get("saran")
    ]
    if saran:
        _daftar_bersurat(elemen, saran, gaya["isi_indent"], penanda="angka_titik")
    else:
        elemen.append(
            Paragraph("Tidak ada saran yang bisa disusun pada periode ini.", gaya["isi_indent"])
        )


def _nomor_halaman(canvas, doc) -> None:
    """Halaman Nota Dinas tidak bernomor; lampiran dinomori mulai 1 di atas."""
    canvas.saveState()
    canvas.setFont("Arial", 10)
    canvas.drawCentredString(A4[0] / 2, A4[1] - 1.3 * cm, str(canvas.getPageNumber() - 1))
    canvas.restoreState()


def render_pdf(laporan: LaporanMingguan) -> bytes:
    """Bangun PDF laporan mingguan untuk satu periode: halaman Nota Dinas,
    lalu lampiran Hasil Analisis (A-F) ditutup blok tanda tangan.

    `laporan.lampiran` boleh None (baris arsip lama, atau susun_lampiran()
    belum pernah berhasil) -- tetap dirender dengan seluruh matra berkata
    "belum disusun", bukan gagal total.
    """
    _pastikan_font_terdaftar()
    label_periode = label_minggu_ke(laporan.periode_mulai)
    tgl = tanggal_surat(laporan.periode_selesai)
    gaya = _stylesheet()
    elemen: list = []

    _halaman_nota_dinas(elemen, gaya, label_periode, tgl)
    elemen.append(PageBreak())
    _kepala_lampiran(elemen, gaya, tgl)
    _isi_laporan(elemen, gaya, laporan, label_periode)
    elemen.append(Spacer(1, 1 * cm))
    _blok_ttd(elemen, gaya, None)

    buffer = BytesIO()
    dokumen = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        topMargin=2.2 * cm,
        bottomMargin=2 * cm,
        leftMargin=2.5 * cm,
        rightMargin=2.2 * cm,
        title=f"Laporan Mingguan {laporan.periode_mulai.isoformat()}",
    )
    dokumen.build(elemen, onLaterPages=_nomor_halaman)
    return buffer.getvalue()
