"""Endpoint publik (read-only) untuk panel monitoring mingguan.

Beda dengan /api/statistik (berita.py): endpoint di sini menyajikan agregat
LINTAS WAKTU (tren per minggu, arsip laporan) alih-alih snapshot atas filter
aktif. `/mingguan/tren` dihitung langsung dari `Berita.tanggal_terbit` tiap
kali dipanggil (query ringan, tidak perlu AI), beda dari
`/mingguan/terbaru`/`/mingguan/riwayat`/`/mingguan/{periode}` yang membaca
tabel `laporan_mingguan` yang sudah diisi job terjadwal
(`crawler/laporan_mingguan.py`), karena narasi ringkasan+saran itu perlu AI
dan sengaja tidak dihitung ulang saat halaman dibuka.
"""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import butuh_peran, pengguna_saat_ini
from ..database import SessionLocal, get_db
from ..models import Berita, BeritaNegara, Klasifikasi, LaporanMingguan, Negara
from ..schemas import (
    LaporanMingguanOut,
    LaporanMingguanRingkasOut,
    NegaraSingkatOut,
    TitikTrenMingguanOut,
    TitikTrenNegaraOut,
    TrenMingguanOut,
    TrenNegaraOut,
)

router = APIRouter(
    prefix="/api/mingguan",
    tags=["mingguan"],
    # Login wajib, sama seperti berita.py: dijaga di level router supaya
    # tidak ada endpoint baca yang lupa ditandai satu per satu.
    dependencies=[Depends(pengguna_saat_ini)],
)


def _minggu_mulai(d: date) -> date:
    return d - timedelta(days=d.weekday())


@router.get("/terbaru", response_model=LaporanMingguanOut)
def terbaru(db: Session = Depends(get_db)):
    laporan = db.scalar(
        select(LaporanMingguan).order_by(LaporanMingguan.periode_mulai.desc()).limit(1)
    )
    if laporan is None:
        raise HTTPException(status_code=404, detail="Belum ada laporan mingguan")
    return laporan


@router.get("/riwayat", response_model=list[LaporanMingguanRingkasOut])
def riwayat(db: Session = Depends(get_db), batas: int = Query(12, ge=1, le=52)):
    return list(
        db.scalars(
            select(LaporanMingguan)
            .order_by(LaporanMingguan.periode_mulai.desc())
            .limit(batas)
        )
    )


@router.get("/tren", response_model=TrenMingguanOut)
def tren(db: Session = Depends(get_db), minggu: int = Query(12, ge=1, le=52)):
    """Volume berita relevan per minggu, N minggu terakhir.

    Dihitung langsung dari `berita`/`klasifikasi` (bukan tabel
    `laporan_mingguan`), chart tren tidak butuh narasi AI, jadi tidak perlu
    menunggu job mingguan untuk terisi.
    """
    sejak = _minggu_mulai(date.today()) - timedelta(weeks=minggu - 1)

    baris = db.execute(
        select(Berita.tanggal_terbit)
        .join(Klasifikasi, Klasifikasi.berita_id == Berita.id)
        .where(
            Berita.status_ai == "selesai",
            Klasifikasi.relevan.is_(True),
            Berita.tanggal_terbit >= sejak,
        )
    ).all()

    hitung: dict[date, int] = {}
    for (tanggal,) in baris:
        if tanggal is None:
            continue
        awal = _minggu_mulai(tanggal)
        hitung[awal] = hitung.get(awal, 0) + 1

    titik = [
        TitikTrenMingguanOut(periode_mulai=sejak + timedelta(weeks=i), jumlah_berita=hitung.get(sejak + timedelta(weeks=i), 0))
        for i in range(minggu)
    ]
    return TrenMingguanOut(titik=titik)


@router.get("/tren-negara", response_model=TrenNegaraOut)
def tren_negara(db: Session = Depends(get_db), minggu: int = Query(12, ge=1, le=52)):
    """Volume berita relevan per minggu, dipecah per negara PELAKU.

    Peran 'pelaku' saja (bukan 'terlibat'), pola sama dengan `/statistik`
    (berita.py): ranking per negara di panel ini menjawab "negara mana yang
    jadi subjek beritanya", bukan "negara mana saja yang disinggung".
    """
    sejak = _minggu_mulai(date.today()) - timedelta(weeks=minggu - 1)

    baris = db.execute(
        select(Berita.tanggal_terbit, Negara.kode_iso, Negara.nama)
        .join(Klasifikasi, Klasifikasi.berita_id == Berita.id)
        .join(BeritaNegara, BeritaNegara.berita_id == Berita.id)
        .join(Negara, Negara.id == BeritaNegara.negara_id)
        .where(
            Berita.status_ai == "selesai",
            Klasifikasi.relevan.is_(True),
            BeritaNegara.role == "pelaku",
            Berita.tanggal_terbit >= sejak,
        )
    ).all()

    per_minggu: dict[date, dict[str, int]] = {}
    nama_negara: dict[str, str] = {}
    for tanggal, kode, nama in baris:
        if tanggal is None:
            continue
        awal = _minggu_mulai(tanggal)
        baris_minggu = per_minggu.setdefault(awal, {})
        baris_minggu[kode] = baris_minggu.get(kode, 0) + 1
        nama_negara[kode] = nama

    titik = []
    for i in range(minggu):
        awal = sejak + timedelta(weeks=i)
        per_negara = per_minggu.get(awal, {})
        titik.append(
            TitikTrenNegaraOut(
                periode_mulai=awal,
                total=sum(per_negara.values()),
                per_negara=per_negara,
            )
        )

    negara = [
        NegaraSingkatOut(kode=kode, nama=nama)
        for kode, nama in sorted(nama_negara.items(), key=lambda kv: kv[1])
    ]
    return TrenNegaraOut(titik=titik, negara=negara)


@router.get("/{periode_mulai}", response_model=LaporanMingguanOut)
def detail(periode_mulai: date, db: Session = Depends(get_db)):
    laporan = db.scalar(
        select(LaporanMingguan).where(LaporanMingguan.periode_mulai == periode_mulai)
    )
    if laporan is None:
        raise HTTPException(status_code=404, detail="Laporan mingguan tidak ditemukan")
    return laporan


def _cari_laporan(db: Session, periode_mulai: date) -> LaporanMingguan:
    laporan = db.scalar(
        select(LaporanMingguan).where(LaporanMingguan.periode_mulai == periode_mulai)
    )
    if laporan is None:
        raise HTTPException(status_code=404, detail="Laporan mingguan tidak ditemukan")
    return laporan


@router.get("/{periode_mulai}/pdf")
def unduh_pdf(periode_mulai: date, db: Session = Depends(get_db)):
    """PDF format Nota Dinas (nota + lampiran "Hasil Analisis Intelijen
    Teknologi Pertahanan") untuk satu periode. Dirender saat diminta, TIDAK
    disimpan sebagai berkas -- lihat docstring app/laporan_pdf.py.

    Login saja sudah cukup (sama seperti endpoint baca lain di router ini):
    ini dokumen baca, penyusunan isinya (yang butuh peran lebih tinggi) ada
    di endpoint /lampiran/ulang di bawah.
    """
    laporan = _cari_laporan(db, periode_mulai)

    from ..laporan_pdf import render_pdf

    pdf_bytes = render_pdf(laporan)
    nama_berkas = f"laporan-mingguan-{periode_mulai.isoformat()}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nama_berkas}"'},
    )


@router.get("/{periode_mulai}/docx")
def unduh_docx(
    periode_mulai: date,
    db: Session = Depends(get_db),
    _: object = Depends(butuh_peran("pengelola", "admin")),
):
    """Word (.docx) berisi draf yang sama dengan PDF (Nota Dinas + Lampiran),
    untuk dikoreksi manual sebelum diedarkan -- lihat docstring
    app/laporan_docx.py.

    Peran dibatasi pengelola/admin (BEDA dari /pdf yang terbuka untuk semua
    pengguna login): ini draf kerja untuk dikoreksi, bukan dokumen baca
    biasa. Keputusan pengguna 4 Oktober 2026: berkas ini MURNI sekali unduh
    -- tidak ada endpoint untuk mengunggah balik hasil editnya ke sistem.
    """
    laporan = _cari_laporan(db, periode_mulai)

    from ..laporan_docx import render_docx

    docx_bytes = render_docx(laporan)
    nama_berkas = f"laporan-mingguan-{periode_mulai.isoformat()}.docx"
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{nama_berkas}"'},
    )


def _susun_ulang_lampiran(periode_mulai: date, periode_selesai: date) -> None:
    """Dijalankan lewat BackgroundTasks -- pola sama dengan
    admin._jalankan_ai(): session request sudah ditutup saat ini berjalan,
    jadi dipakai SessionLocal() sendiri, bukan session dependency."""
    from crawler.laporan_mingguan import susun_lampiran

    with SessionLocal() as db:
        laporan = db.scalar(
            select(LaporanMingguan).where(LaporanMingguan.periode_mulai == periode_mulai)
        )
        if laporan is None:
            return
        try:
            laporan.lampiran = susun_lampiran(db, periode_mulai, periode_selesai)
        except Exception as exc:  # noqa: BLE001
            from datetime import datetime

            laporan.lampiran = {
                "status": "gagal",
                "catatan_status": f"{type(exc).__name__}: {str(exc)[:400]}",
                "dibuat_pada": datetime.now().isoformat(timespec="seconds"),
                "model_versi": None,
                "per_matra": {},
            }
        db.commit()


@router.post("/{periode_mulai}/lampiran/ulang", status_code=202)
def susun_ulang_lampiran(
    periode_mulai: date,
    tugas: BackgroundTasks,
    db: Session = Depends(get_db),
    _: object = Depends(butuh_peran("pengelola", "admin")),
):
    """Susun ulang lampiran Nota Dinas untuk periode ini di latar belakang.

    Peran dibatasi pengelola/admin (bukan sekadar login) karena ini memicu
    beberapa panggilan AI (Ollama) yang bisa berjalan beberapa menit --
    sama seperti /api/admin/berita/{id}/proses-ulang.
    """
    laporan = _cari_laporan(db, periode_mulai)
    tugas.add_task(_susun_ulang_lampiran, periode_mulai, laporan.periode_selesai)
    return {"detail": "Penyusunan ulang lampiran dimulai di latar belakang."}
