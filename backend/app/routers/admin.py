"""Endpoint tulis untuk panel admin (brief bagian 8).

SEMUA endpoint di sini butuh token admin. Tidak ada satu pun yang bisa
dijangkau tanpa login — termasuk yang sekadar membaca antrean, karena isinya
memuat pesan kegagalan internal yang tidak perlu terlihat publik.

ALUR PEMROSESAN AI: LATAR BELAKANG, BUKAN SINKRON
Satu artikel butuh ~63 detik pada mesin pengembangan. Kalau POST menunggu
sampai selesai, admin menatap spinner semenit penuh dan hasilnya hilang begitu
koneksi terputus. Jadi berita disimpan lebih dulu sebagai 'menunggu' (sudah
aman di database), pemrosesan berjalan di latar belakang, dan frontend
memantau lewat /status. Efek sampingnya menguntungkan: antreannya SAMA dengan
antrean crawler, jadi kalau proses latar belakang gagal karena Ollama sedang
memuat model, batch harian otomatis mengambilnya kembali.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from ..auth import butuh_peran
from ..database import SessionLocal, get_db
from ..models import (
    BENTUK_VALID,
    KATEGORI_TAMBAHAN_VALID,
    MATRA_VALID,
    TIER_VALID,
    Berita,
    BeritaNegara,
    Klasifikasi,
    Negara,
    Sumber,
    User,
    pisah_klasifikasi_operasi,
)
from ..schemas import (
    AntreanItemOut,
    AntreanOut,
    BeritaDetailOut,
    BeritaMasukIn,
    BeritaSuntingIn,
    StatusProsesOut,
)
from .berita import _rakit_ringkas

router = APIRouter(prefix="/api/admin", tags=["admin"])


# ---------------------------------------------------------------------------
# Pembantu
# ---------------------------------------------------------------------------


_KLASIFIKASI_OPERASI_VALID = MATRA_VALID + KATEGORI_TAMBAHAN_VALID


def _validasi_pilihan(
    klasifikasi_operasi: str | None, bentuk: str | None, tier: str | None
) -> None:
    """Tolak nilai di luar daftar sebelum menyentuh database.

    CHECK constraint di tabel sudah menjaga hal yang sama, tapi pelanggarannya
    muncul sebagai IntegrityError — 500 dengan pesan Postgres mentah. Diperiksa
    di sini supaya admin menerima 422 yang menyebut nilai apa saja yang sah.

    `klasifikasi_operasi` divalidasi terhadap GABUNGAN matra + kategori
    tambahan (enam nilai) — satu keputusan klasifikasi, dipecah ke kolom
    yang tepat oleh pisah_klasifikasi_operasi() setelah lolos di sini.
    """
    if (
        klasifikasi_operasi is not None
        and klasifikasi_operasi not in _KLASIFIKASI_OPERASI_VALID
    ):
        raise HTTPException(
            422,
            "Klasifikasi operasi tidak dikenal. Pilihan: "
            f"{', '.join(_KLASIFIKASI_OPERASI_VALID)}",
        )
    if bentuk is not None and bentuk not in BENTUK_VALID:
        raise HTTPException(
            422, f"Bentuk tidak dikenal. Pilihan: {', '.join(BENTUK_VALID)}"
        )
    if tier is not None and tier not in TIER_VALID:
        raise HTTPException(
            422, f"Tier tidak dikenal. Pilihan: {', '.join(TIER_VALID)}"
        )


def _sumber_untuk(db: Session, nama_media: str, tier: str) -> Sumber:
    """Ambil sumber yang sudah ada, atau buat baru.

    Sengaja TIDAK menimpa tier sumber yang sudah ada: sumber crawler punya tier
    hasil verifikasi manual berikut catatan kepatuhannya, dan satu input admin
    yang salah pilih tidak boleh diam-diam menurunkan kredibilitas seluruh
    berita dari media itu.
    """
    nama = " ".join(nama_media.split()).strip()
    sumber = db.scalar(
        select(Sumber).where(func.lower(Sumber.nama_media) == nama.lower())
    )
    if sumber is None:
        sumber = Sumber(
            nama_media=nama,
            tier_kredibilitas=tier,
            catatan_kepatuhan=(
                "Ditambahkan lewat input manual admin — robots.txt/ToS belum "
                "diverifikasi karena tidak di-crawl otomatis."
            ),
        )
        db.add(sumber)
        db.flush()
    return sumber


def _pasang_negara(
    db: Session, berita_id: int, pelaku: str, terlibat: list[str]
) -> None:
    """Tulis ulang relasi berita-negara. Kode yang tidak dikenal diabaikan."""
    db.execute(delete(BeritaNegara).where(BeritaNegara.berita_id == berita_id))
    db.flush()

    peta = {kode: nid for kode, nid in db.execute(select(Negara.kode_iso, Negara.id))}
    if pelaku not in peta:
        raise HTTPException(
            422,
            f"Negara '{pelaku}' belum terdaftar. "
            "Ambil daftar yang sah dari /api/negara.",
        )

    db.add(BeritaNegara(berita_id=berita_id, negara_id=peta[pelaku], role="pelaku"))
    for kode in dict.fromkeys(terlibat):  # dedup, urutan tetap
        if kode != pelaku and kode in peta:
            db.add(
                BeritaNegara(
                    berita_id=berita_id, negara_id=peta[kode], role="terlibat"
                )
            )


def _jalankan_ai(berita_id: int) -> None:
    """Tugas latar belakang. WAJIB memakai session sendiri.

    Session milik request sudah ditutup saat BackgroundTasks berjalan (respons
    sudah terkirim), jadi memakainya di sini menghasilkan error koneksi yang
    tidak terlihat siapa pun — kegagalannya senyap karena sudah tidak ada lagi
    respons HTTP tempat menampilkannya.
    """
    from crawler.pipeline_harian import proses_satu

    with SessionLocal() as db:
        try:
            proses_satu(db, berita_id)
        except Exception as exc:  # noqa: BLE001
            # Jangan sampai tugas latar belakang mati tanpa jejak: tulis
            # sebabnya ke berita itu sendiri supaya muncul di panel antrean.
            db.rollback()
            berita = db.get(Berita, berita_id)
            if berita is not None:
                berita.status_ai = "gagal"
                berita.catatan_status = f"{type(exc).__name__}: {str(exc)[:400]}"
                db.commit()


def _detail(db: Session, berita: Berita) -> BeritaDetailOut:
    dasar = _rakit_ringkas(db, [berita])[0]
    return BeritaDetailOut(
        **dasar.model_dump(),
        alasan_klasifikasi=(
            berita.klasifikasi.alasan_klasifikasi if berita.klasifikasi else None
        ),
        catatan_filter=berita.catatan_filter,
    )


def _muat_lengkap(db: Session, berita_id: int) -> Berita | None:
    return db.scalar(
        select(Berita)
        .where(Berita.id == berita_id)
        .options(
            selectinload(Berita.sumber),
            selectinload(Berita.klasifikasi),
            selectinload(Berita.ringkasan),
        )
    )


# ---------------------------------------------------------------------------
# Tambah berita manual
# ---------------------------------------------------------------------------


@router.post("/berita", response_model=StatusProsesOut, status_code=201)
def tambah_berita(
    data: BeritaMasukIn,
    tugas: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(butuh_peran("pengelola", "admin")),
):
    """Simpan berita manual lalu antre ke pipeline AI yang sama dengan crawler."""
    from crawler.dedup import hash_dedup

    _validasi_pilihan(data.klasifikasi_operasi, data.bentuk, data.tier)

    kunci = hash_dedup(data.judul, data.tanggal_terbit)
    kembar = db.scalar(select(Berita).where(Berita.hash_dedup == kunci))
    if kembar is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Berita dengan judul dan tanggal yang sama sudah ada "
            f"(id {kembar.id}).",
        )

    sumber = _sumber_untuk(db, data.nama_media, data.tier)

    berita = Berita(
        judul=data.judul.strip(),
        url=(data.url or "").strip() or "#",
        tanggal_terbit=data.tanggal_terbit,
        tanggal_crawl=datetime.now(),
        teks_mentah=data.teks,
        bahasa="id",
        sumber_id=sumber.id,
        hash_dedup=kunci,
        asal_input="admin_input",
        ditambahkan_oleh=user.id,
        status_ai="menunggu",
        catatan_filter=(
            f"input manual oleh {user.username} — tanpa filter negara otomatis"
        ),
    )
    db.add(berita)
    db.flush()

    _pasang_negara(db, berita.id, data.negara_kode, data.negara_terlibat)

    # Label acuan admin ditulis SEKARANG, sebelum AI jalan, dan ditandai
    # dikoreksi_oleh. Dua alasan: (1) berita langsung punya klasifikasi yang
    # masuk akal walau pemrosesan AI belum atau tidak pernah selesai; (2) tanda
    # itu yang membuat simpan_hasil_ai() tahu harus mempertahankan label admin
    # alih-alih menimpanya — termasuk kalau yang memprosesnya nanti batch
    # harian, yang sama sekali tidak tahu berita ini datang dari form admin.
    # matra_ai/kategori_tambahan_ai SENGAJA dibiarkan kosong di sini (bukan
    # disamakan dengan matra/kategori_tambahan): baris ini baru label acuan
    # admin sebelum AI benar-benar jalan (status_ai='menunggu'). Begitu AI
    # selesai, simpan_hasil_ai() menulis prediksi AI SUNGGUHAN ke *_ai, lalu
    # mempertahankan matra/kategori_tambahan admin lewat mekanisme `koreksi`
    # — pola sama persis dengan sebelum taksonomi dipisah.
    matra, kategori_tambahan = pisah_klasifikasi_operasi(data.klasifikasi_operasi)
    db.add(
        Klasifikasi(
            berita_id=berita.id,
            matra=matra,
            kategori_tambahan=kategori_tambahan,
            bentuk=data.bentuk,
            confidence_score=0.0,
            relevan=True,
            alasan_klasifikasi="Label acuan admin; menunggu pemrosesan AI.",
            dikoreksi_oleh=user.id,
            dikoreksi_pada=datetime.now(),
        )
    )
    db.commit()

    tugas.add_task(_jalankan_ai, berita.id)

    return StatusProsesOut(
        id=berita.id,
        status_ai="menunggu",
        catatan_status=None,
        selesai=False,
        berita=None,
    )


@router.get("/berita/{berita_id}/status", response_model=StatusProsesOut)
def status_proses(
    berita_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(butuh_peran("pengelola", "admin")),
):
    """Dipanggil berulang oleh panel admin sampai `selesai` bernilai true."""
    berita = _muat_lengkap(db, berita_id)
    if berita is None:
        raise HTTPException(404, "Berita tidak ditemukan")

    return StatusProsesOut(
        id=berita.id,
        status_ai=berita.status_ai,
        catatan_status=berita.catatan_status,
        selesai=berita.status_ai in ("selesai", "gagal"),
        berita=_detail(db, berita) if berita.status_ai == "selesai" else None,
    )


# ---------------------------------------------------------------------------
# Sunting dan hapus
# ---------------------------------------------------------------------------


@router.patch("/berita/{berita_id}", response_model=BeritaDetailOut)
def sunting_berita(
    berita_id: int,
    data: BeritaSuntingIn,
    db: Session = Depends(get_db),
    user: User = Depends(butuh_peran("pengelola", "admin")),
):
    """Ubah metadata dan label. Teks mentah serta ringkasan AI tidak berubah.

    Berlaku untuk berita crawler maupun input admin: mengoreksi klasifikasi
    yang salah pada berita crawler justru inti dari evaluasi (brief bagian
    10) — prediksi AI tetap tersimpan di `matra_ai`/`kategori_tambahan_ai`
    sebagai pembanding.
    """
    _validasi_pilihan(data.klasifikasi_operasi, data.bentuk, data.tier)

    berita = _muat_lengkap(db, berita_id)
    if berita is None:
        raise HTTPException(404, "Berita tidak ditemukan")

    if data.judul is not None:
        berita.judul = data.judul.strip()
    if data.url is not None:
        berita.url = data.url.strip() or "#"
    if data.tanggal_terbit is not None:
        berita.tanggal_terbit = data.tanggal_terbit
    if data.nama_media is not None:
        tier_dipakai = data.tier or (
            berita.sumber.tier_kredibilitas if berita.sumber else "Media Umum"
        )
        berita.sumber_id = _sumber_untuk(db, data.nama_media, tier_dipakai).id

    if data.negara_kode is not None:
        terlibat = [
            kode
            for (kode,) in db.execute(
                select(Negara.kode_iso)
                .join(BeritaNegara, BeritaNegara.negara_id == Negara.id)
                .where(
                    BeritaNegara.berita_id == berita_id,
                    BeritaNegara.role == "terlibat",
                )
            )
        ]
        _pasang_negara(db, berita_id, data.negara_kode, terlibat)

    if data.klasifikasi_operasi is not None or data.bentuk is not None:
        klas = db.get(Klasifikasi, berita_id)
        if klas is None:
            raise HTTPException(
                409,
                "Berita ini belum punya klasifikasi — proses AI dulu sebelum "
                "labelnya dikoreksi.",
            )
        nilai_lama = klas.matra if klas.matra is not None else klas.kategori_tambahan
        berubah = (
            data.klasifikasi_operasi is not None
            and data.klasifikasi_operasi != nilai_lama
        ) or (data.bentuk is not None and data.bentuk != klas.bentuk)
        if data.klasifikasi_operasi is not None:
            # Prediksi AI diamankan sekali, saat koreksi PERTAMA. Tanpa penjaga
            # ini, koreksi kedua akan menyalin label koreksi pertama ke *_ai
            # dan prediksi asli mesin hilang — yang tersisa jadi pasangan
            # (koreksi, koreksi) yang tidak berarti apa pun untuk evaluasi.
            # Diperiksa lewat KEDUA kolom _ai sekaligus: tepat satu yang
            # terisi untuk baris yang pernah diproses AI (mengikuti XOR
            # matra/kategori_tambahan), jadi keduanya None berarti belum
            # pernah dikoreksi sama sekali.
            if klas.matra_ai is None and klas.kategori_tambahan_ai is None:
                klas.matra_ai = klas.matra
                klas.kategori_tambahan_ai = klas.kategori_tambahan
            klas.matra, klas.kategori_tambahan = pisah_klasifikasi_operasi(
                data.klasifikasi_operasi
            )
        if data.bentuk is not None:
            klas.bentuk = data.bentuk
        if berubah:
            klas.dikoreksi_oleh = user.id
            klas.dikoreksi_pada = datetime.now()

    db.commit()

    segar = _muat_lengkap(db, berita_id)
    assert segar is not None  # baru saja di-commit dalam transaksi yang sama
    return _detail(db, segar)


@router.delete("/berita/{berita_id}", status_code=204)
def hapus_berita(
    berita_id: int,
    db: Session = Depends(get_db),
    # Hapus permanen: hanya admin, bukan pengelola. Beda dari 5 endpoint lain
    # di router ini yang menerima pengelola juga.
    user: User = Depends(butuh_peran("admin")),
):
    """Hanya berita input manual yang boleh dihapus.

    Berita crawler sengaja dilindungi: menghapusnya tidak menghentikan apa pun
    — crawler berikutnya akan mengambilnya lagi dari feed yang sama — sementara
    jejak kenapa berita itu pernah masuk ikut hilang. Untuk menyembunyikan
    berita crawler yang tidak layak tampil, jalurnya lewat penilaian relevan
    pada klasifikasi, bukan penghapusan.
    """
    berita = db.get(Berita, berita_id)
    if berita is None:
        raise HTTPException(404, "Berita tidak ditemukan")
    if berita.asal_input != "admin_input":
        raise HTTPException(
            403, "Berita dari crawler tidak dapat dihapus lewat panel admin."
        )

    # Relasi berita_negara dan berita_entitas memakai ondelete CASCADE di
    # database, tetapi ORM tidak tahu itu (keduanya bukan relationship pada
    # model Berita), jadi barisnya dihapus eksplisit di sini. Tanpa ini,
    # penghapusan gagal karena pelanggaran foreign key.
    from ..models import BeritaEntitas

    db.execute(delete(BeritaEntitas).where(BeritaEntitas.berita_id == berita_id))
    db.execute(delete(BeritaNegara).where(BeritaNegara.berita_id == berita_id))
    db.delete(berita)
    db.commit()


# ---------------------------------------------------------------------------
# Antrean pemrosesan
# ---------------------------------------------------------------------------


@router.get("/antrean", response_model=AntreanOut)
def antrean(
    db: Session = Depends(get_db),
    user: User = Depends(butuh_peran("pengelola", "admin")),
    batas: int = Query(50, le=200),
):
    """Berita yang belum atau gagal diproses AI, beserta alasannya."""
    per_status = {
        s: n
        for s, n in db.execute(
            select(Berita.status_ai, func.count()).group_by(Berita.status_ai)
        )
    }

    baris = db.scalars(
        select(Berita)
        .where(Berita.status_ai.in_(("menunggu", "gagal")))
        .options(selectinload(Berita.sumber))
        # Yang gagal lebih dulu: itu yang butuh keputusan manusia, sedangkan
        # yang menunggu akan terurus sendiri oleh batch harian.
        .order_by(Berita.status_ai.desc(), Berita.tanggal_crawl.desc())
        .limit(batas)
    )

    return AntreanOut(
        per_status=per_status,
        item=[
            AntreanItemOut(
                id=b.id,
                judul=b.judul,
                status_ai=b.status_ai,
                catatan_status=b.catatan_status,
                asal_input=b.asal_input,
                nama_media=b.sumber.nama_media if b.sumber else None,
                tanggal_crawl=b.tanggal_crawl,
            )
            for b in baris
        ],
    )


@router.post("/berita/{berita_id}/proses-ulang", response_model=StatusProsesOut)
def proses_ulang(
    berita_id: int,
    tugas: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(butuh_peran("pengelola", "admin")),
):
    """Kembalikan berita ke antrean lalu langsung jalankan ulang.

    Berlaku untuk status apa pun, termasuk 'selesai' — kadang yang perlu
    diulang justru berita yang tercatat berhasil tapi ringkasannya jelas
    keliru.

    KECUALI berita yang teks mentahnya sudah diarsipkan (crawler/retensi.py):
    menjalankan AI atas teks kosong akan menghasilkan ringkasan karangan yang
    tersimpan sebagai data sah — risiko yang SAMA PERSIS dengan alasan
    `KandidatBerita` dipisah dari `Berita` (lihat docstring modul di
    app/models.py).
    """
    berita = db.get(Berita, berita_id)
    if berita is None:
        raise HTTPException(404, "Berita tidak ditemukan")
    if berita.teks_diarsipkan_pada is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Teks asli berita ini sudah diarsipkan (retensi data) — tidak "
            "bisa diproses ulang. Buka tautan sumber untuk membaca teks "
            "aslinya.",
        )

    berita.status_ai = "menunggu"
    berita.catatan_status = f"diproses ulang atas permintaan {user.username}"
    db.commit()

    tugas.add_task(_jalankan_ai, berita.id)
    return StatusProsesOut(
        id=berita.id,
        status_ai="menunggu",
        catatan_status=berita.catatan_status,
        selesai=False,
        berita=None,
    )
