"""Endpoint baca untuk dashboard (login wajib, semua peran boleh baca).

Semua endpoint di sini hanya menyajikan berita yang SUDAH selesai diproses AI
(`status_ai='selesai'`). Berita yang masih mengantre atau gagal tidak bocor ke
dashboard, tapi tetap terhitung di /meta, supaya halaman "Tentang Data" bisa
jujur menyebut ada berapa yang belum terproses (brief bagian 4).

Filter relevansi AI juga dihormati: berita yang dinilai TIDAK relevan tetap
disimpan (agar bisa diaudit kenapa tidak muncul) tapi tidak ditampilkan.

Seluruh router ini dijaga di level router (dependencies=), bukan per
endpoint: login wajib mensyaratkan SEMUA endpoint baca tertutup tanpa
akun, dan menaruh satu dependency di sini menutup semuanya sekaligus tanpa
risiko ada satu endpoint yang lupa ditandai satu per satu.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..auth import pengguna_saat_ini
from ..database import get_db
from ..models import (
    Berita,
    BeritaEntitas,
    BeritaNegara,
    EntitasAlutsista,
    Klasifikasi,
    Negara,
    Sumber,
    User,
)
from ..schemas import (
    BeritaDetailOut,
    BeritaRingkasOut,
    HitungNegaraOut,
    JumlahBeritaOut,
    MetaDataOut,
    NegaraOut,
    RingkasanOut,
    SumberOut,
    StatistikOut,
)

router = APIRouter(
    prefix="/api",
    tags=["berita"],
    dependencies=[Depends(pengguna_saat_ini)],
)


# ---------------------------------------------------------------------------
# Pembantu
# ---------------------------------------------------------------------------


def _query_tampil():
    """Basis query berita yang layak tampil di dashboard.

    Dipakai ulang oleh /berita dan /statistik supaya definisi "layak tampil"
    tidak bercabang — kalau nanti berubah, cukup diubah di satu tempat, dan
    daftar berita tidak akan pernah berbeda dari angka statistiknya.
    """
    return (
        select(Berita)
        .join(Klasifikasi, Klasifikasi.berita_id == Berita.id)
        .where(Berita.status_ai == "selesai", Klasifikasi.relevan.is_(True))
    )


def _terapkan_filter(stmt, dari, sampai, matra, kategori_tambahan, negara, bentuk):
    if dari:
        stmt = stmt.where(Berita.tanggal_terbit >= dari)
    if sampai:
        stmt = stmt.where(Berita.tanggal_terbit <= sampai)
    if matra:
        stmt = stmt.where(Klasifikasi.matra.in_(matra))
    if kategori_tambahan:
        stmt = stmt.where(Klasifikasi.kategori_tambahan.in_(kategori_tambahan))
    if bentuk:
        stmt = stmt.where(Klasifikasi.bentuk.in_(bentuk))
    if negara:
        # Cocok bila negara terkait DALAM peran apa pun (pelaku atau terlibat) —
        # kalau hanya 'pelaku', berita kerja sama Indonesia-Prancis akan hilang
        # saat pengguna memfilter Indonesia, padahal jelas menyangkut Indonesia.
        stmt = stmt.where(
            Berita.id.in_(
                select(BeritaNegara.berita_id)
                .join(Negara, Negara.id == BeritaNegara.negara_id)
                .where(Negara.kode_iso.in_(negara))
            )
        )
    return stmt


def _ke_ringkasan(r) -> RingkasanOut | None:
    if r is None:
        return None
    return RingkasanOut(
        what=r.what, who=r.who, when=r.when, where=r.where,
        why=r.why, how=r.how,
        ringkasan_inti=r.ringkasan_inti,
        model_versi=r.model_versi,
        dihasilkan_pada=r.dihasilkan_pada,
    )


def _rakit_ringkas(db: Session, baris: list[Berita]) -> list[BeritaRingkasOut]:
    """Gabungkan relasi jadi bentuk datar yang dipakai frontend.

    Relasi diambil sekali untuk SELURUH batch (bukan per berita) supaya tidak
    terjadi N+1 query — dengan 30+ berita per halaman, pola per-baris berarti
    puluhan round-trip ke database untuk satu permintaan.
    """
    if not baris:
        return []

    ids = [b.id for b in baris]

    peta_negara: dict[int, dict[str, list[str]]] = {i: {"pelaku": [], "terlibat": []} for i in ids}
    for berita_id, kode, peran in db.execute(
        select(BeritaNegara.berita_id, Negara.kode_iso, BeritaNegara.role)
        .join(Negara, Negara.id == BeritaNegara.negara_id)
        .where(BeritaNegara.berita_id.in_(ids))
    ):
        peta_negara[berita_id].setdefault(peran, []).append(kode)

    # Username penginput, sekali query untuk seluruh batch. Ditampilkan sebagai
    # transparansi asal berita (brief bagian 4): pembaca berhak tahu berita ini
    # dimasukkan manusia, dan siapa.
    peta_user: dict[int, str] = {
        uid: nama
        for uid, nama in db.execute(
            select(User.id, User.username).where(
                User.id.in_([b.ditambahkan_oleh for b in baris if b.ditambahkan_oleh])
            )
        )
    }

    peta_entitas: dict[int, list[str]] = {i: [] for i in ids}
    for berita_id, nama in db.execute(
        select(BeritaEntitas.berita_id, EntitasAlutsista.nama)
        .join(EntitasAlutsista, EntitasAlutsista.id == BeritaEntitas.entitas_id)
        .where(BeritaEntitas.berita_id.in_(ids))
    ):
        peta_entitas[berita_id].append(nama)

    hasil = []
    for b in baris:
        k = b.klasifikasi
        neg = peta_negara.get(b.id, {})
        pelaku = neg.get("pelaku") or []
        hasil.append(
            BeritaRingkasOut(
                id=b.id,
                judul=b.judul,
                url=b.url,
                tanggal_terbit=b.tanggal_terbit,
                tanggal_crawl=b.tanggal_crawl,
                bahasa=b.bahasa,
                nama_media=b.sumber.nama_media if b.sumber else None,
                tier=b.sumber.tier_kredibilitas if b.sumber else None,
                negara_kode=pelaku[0] if pelaku else None,
                negara_terlibat=neg.get("terlibat") or [],
                matra=k.matra if k else None,
                bentuk=k.bentuk if k else None,
                confidence=k.confidence_score if k else None,
                relevan=k.relevan if k else None,
                matra_ai=k.matra_ai if k else None,
                kategori_tambahan=k.kategori_tambahan if k else None,
                kategori_tambahan_ai=k.kategori_tambahan_ai if k else None,
                asal_input=b.asal_input,
                ditambahkan_oleh=peta_user.get(b.ditambahkan_oleh or -1),
                entitas=peta_entitas.get(b.id, []),
                ringkasan=_ke_ringkasan(b.ringkasan),
                teks_diarsipkan_pada=b.teks_diarsipkan_pada,
            )
        )
    return hasil


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.get("/negara", response_model=list[NegaraOut])
def daftar_negara(db: Session = Depends(get_db)):
    """Negara yang dipantau, untuk mengisi filter & poligon globe."""
    return [
        NegaraOut(
            kode=n.kode_iso,
            nama=n.nama,
            lat=n.koordinat_lat,
            lng=n.koordinat_lng,
            konteks=n.konteks,
        )
        for n in db.scalars(select(Negara).order_by(Negara.nama))
    ]


@router.get("/sumber", response_model=list[SumberOut])
def daftar_sumber(db: Session = Depends(get_db)):
    """Sumber yang dipakai crawler, apa adanya dari database.

    Halaman "Tentang Data" dulu memuat daftar sumber yang diketik tangan di
    frontend, dan isinya menyimpang jauh dari kenyataan: mencantumkan Janes
    (justru dikeluarkan karena robots.txt melarang), GDELT sebagai sumber
    aktif (berkasnya masih kosong saat itu), serta beberapa kanal resmi yang
    tidak pernah terdaftar sama sekali. Halaman transparansi yang daftar
    sumbernya karangan adalah cacat yang paling perlu diperbaiki di sana.
    """
    baris = db.execute(
        select(
            Sumber.nama_media,
            Sumber.tier_kredibilitas,
            Sumber.negara_asal,
            Sumber.url_rss,
            Sumber.robots_dicek_pada,
            Sumber.catatan_kepatuhan,
            func.count(Berita.id),
        )
        .outerjoin(Berita, Berita.sumber_id == Sumber.id)
        .group_by(
            Sumber.id,
            Sumber.nama_media,
            Sumber.tier_kredibilitas,
            Sumber.negara_asal,
            Sumber.url_rss,
            Sumber.robots_dicek_pada,
            Sumber.catatan_kepatuhan,
        )
        .order_by(func.count(Berita.id).desc(), Sumber.nama_media)
    )
    return [
        SumberOut(
            nama_media=nama,
            tier_kredibilitas=tier,
            negara_asal=asal,
            url_rss=rss,
            robots_dicek_pada=dicek,
            catatan_kepatuhan=catatan,
            jumlah_berita=jml,
        )
        for nama, tier, asal, rss, dicek, catatan, jml in baris
    ]


@router.get("/berita", response_model=list[BeritaRingkasOut])
def daftar_berita(
    db: Session = Depends(get_db),
    dari: date | None = Query(None, description="Tanggal terbit paling awal"),
    sampai: date | None = Query(None, description="Tanggal terbit paling akhir"),
    matra: list[str] | None = Query(None, description="Filter matra (boleh berulang)"),
    kategori_tambahan: list[str] | None = Query(
        None, description="Filter kategori tambahan non-matra (boleh berulang)"
    ),
    negara: list[str] | None = Query(None, description="Kode ISO-3 (boleh berulang)"),
    bentuk: list[str] | None = Query(None, description="Bentuk kerja sama"),
    batas: int = Query(200, le=1000, description="Maksimum baris"),
):
    stmt = _terapkan_filter(
        _query_tampil(), dari, sampai, matra, kategori_tambahan, negara, bentuk
    ).options(
        selectinload(Berita.sumber),
        selectinload(Berita.klasifikasi),
        selectinload(Berita.ringkasan),
    )
    stmt = stmt.order_by(Berita.tanggal_terbit.desc().nullslast()).limit(batas)
    return _rakit_ringkas(db, list(db.scalars(stmt).unique()))


@router.get("/berita/jumlah", response_model=JumlahBeritaOut)
def jumlah_berita(
    db: Session = Depends(get_db),
    dari: date | None = Query(None, description="Tanggal terbit paling awal"),
    sampai: date | None = Query(None, description="Tanggal terbit paling akhir"),
    matra: list[str] | None = Query(None, description="Filter matra (boleh berulang)"),
    kategori_tambahan: list[str] | None = Query(
        None, description="Filter kategori tambahan non-matra (boleh berulang)"
    ),
    negara: list[str] | None = Query(None, description="Kode ISO-3 (boleh berulang)"),
    bentuk: list[str] | None = Query(None, description="Bentuk kerja sama"),
):
    """Jumlah berita layak tampil pada filter yang sama dengan /berita, tanpa
    batas baris. Didaftarkan SEBELUM /berita/{berita_id} supaya "jumlah" tidak
    dicocokkan sebagai id."""
    sub = _terapkan_filter(
        _query_tampil(), dari, sampai, matra, kategori_tambahan, negara, bentuk
    ).subquery()
    per_asal = {
        asal: n
        for asal, n in db.execute(
            select(sub.c.asal_input, func.count()).group_by(sub.c.asal_input)
        )
    }
    return JumlahBeritaOut(jumlah=sum(per_asal.values()), per_asal=per_asal)


@router.get("/berita/{berita_id}", response_model=BeritaDetailOut)
def detail_berita(berita_id: int, db: Session = Depends(get_db)):
    b = db.scalar(
        select(Berita)
        .where(Berita.id == berita_id)
        .options(
            selectinload(Berita.sumber),
            selectinload(Berita.klasifikasi),
            selectinload(Berita.ringkasan),
        )
    )
    if b is None:
        raise HTTPException(status_code=404, detail="Berita tidak ditemukan")

    dasar = _rakit_ringkas(db, [b])[0]
    return BeritaDetailOut(
        **dasar.model_dump(),
        alasan_klasifikasi=b.klasifikasi.alasan_klasifikasi if b.klasifikasi else None,
        catatan_filter=b.catatan_filter,
    )


@router.get("/statistik", response_model=StatistikOut)
def statistik(
    db: Session = Depends(get_db),
    dari: date | None = None,
    sampai: date | None = None,
    matra: list[str] | None = Query(None),
    kategori_tambahan: list[str] | None = Query(None),
    negara: list[str] | None = Query(None),
    bentuk: list[str] | None = Query(None),
):
    """Agregat untuk heatmap globe dan chart — dihitung di DB, bukan di klien.

    Frontend memang bisa menghitung sendiri dari /berita, tapi hanya atas baris
    yang sempat diunduh. Kalau nanti daftar dipaginasi, angka yang dihitung di
    klien akan diam-diam menjadi salah.
    """
    stmt = _terapkan_filter(
        _query_tampil(), dari, sampai, matra, kategori_tambahan, negara, bentuk
    )
    ids = [row for row in db.scalars(stmt.with_only_columns(Berita.id))]

    if not ids:
        return StatistikOut(
            total_berita=0,
            negara_aktif=0,
            per_negara=[],
            per_matra={},
            per_kategori_tambahan={},
            per_bentuk={},
        )

    per_negara = [
        HitungNegaraOut(kode=kode, nama=nama, jumlah=jml)
        for kode, nama, jml in db.execute(
            select(Negara.kode_iso, Negara.nama, func.count(BeritaNegara.berita_id))
            .join(BeritaNegara, BeritaNegara.negara_id == Negara.id)
            .where(
                BeritaNegara.berita_id.in_(ids),
                BeritaNegara.role == "pelaku",
            )
            .group_by(Negara.kode_iso, Negara.nama)
            .order_by(func.count(BeritaNegara.berita_id).desc())
        )
    ]

    # is_not(None): matra bisa NULL sekarang (baris berkategori tambahan),
    # dan kunci None tidak cocok dengan dict[str, int] StatistikOut.
    per_matra = {
        m: n
        for m, n in db.execute(
            select(Klasifikasi.matra, func.count())
            .where(Klasifikasi.berita_id.in_(ids), Klasifikasi.matra.is_not(None))
            .group_by(Klasifikasi.matra)
        )
    }
    per_kategori_tambahan = {
        k: n
        for k, n in db.execute(
            select(Klasifikasi.kategori_tambahan, func.count())
            .where(
                Klasifikasi.berita_id.in_(ids),
                Klasifikasi.kategori_tambahan.is_not(None),
            )
            .group_by(Klasifikasi.kategori_tambahan)
        )
    }
    per_bentuk = {
        b: n
        for b, n in db.execute(
            select(Klasifikasi.bentuk, func.count())
            .where(Klasifikasi.berita_id.in_(ids), Klasifikasi.bentuk.is_not(None))
            .group_by(Klasifikasi.bentuk)
        )
    }

    return StatistikOut(
        total_berita=len(ids),
        negara_aktif=len(per_negara),
        per_negara=per_negara,
        per_matra=per_matra,
        per_kategori_tambahan=per_kategori_tambahan,
        per_bentuk=per_bentuk,
    )


@router.get("/meta", response_model=MetaDataOut)
def metadata(db: Session = Depends(get_db)):
    """Angka untuk halaman "Tentang Data" — termasuk yang BELUM terproses.

    Sengaja tidak memakai _query_tampil(): justru berita yang gagal/mengantre
    yang perlu terlihat di sini. Halaman transparansi yang hanya melaporkan
    keberhasilan bukan halaman transparansi.
    """
    per_status = {
        s: n
        for s, n in db.execute(
            select(Berita.status_ai, func.count()).group_by(Berita.status_ai)
        )
    }
    per_asal = {
        a: n
        for a, n in db.execute(
            select(Berita.asal_input, func.count()).group_by(Berita.asal_input)
        )
    }
    paling_awal, paling_akhir = db.execute(
        select(func.min(Berita.tanggal_terbit), func.max(Berita.tanggal_terbit))
    ).one()

    from ..models import RingkasanBerita

    versi = [
        v
        for v in db.scalars(
            select(RingkasanBerita.model_versi).distinct()
        )
    ]

    total_teks_diarsipkan = (
        db.scalar(
            select(func.count())
            .select_from(Berita)
            .where(Berita.teks_diarsipkan_pada.is_not(None))
        )
        or 0
    )

    return MetaDataOut(
        total_berita=db.scalar(select(func.count()).select_from(Berita)) or 0,
        total_sumber=db.scalar(select(func.count()).select_from(Sumber)) or 0,
        crawl_terakhir=db.scalar(select(func.max(Berita.tanggal_crawl))),
        rentang_terbit={"dari": paling_awal, "sampai": paling_akhir},
        per_status_ai=per_status,
        per_asal_input=per_asal,
        model_versi_terpakai=versi,
        total_teks_diarsipkan=total_teks_diarsipkan,
    )
