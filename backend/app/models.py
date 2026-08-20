"""Model ORM — mengikuti skema brief bagian 7.

EMPAT PENYIMPANGAN DARI BRIEF, semuanya berdasarkan temuan nyata (bukan
improvisasi). Brief bagian 7 perlu diperbarui menyesuaikan ini:

1. `Klasifikasi.matra` menerima 5 nilai, bukan 4 — ditambah "lintas-matra".
   Alasan: checkpoint evaluasi 5 artikel menemukan model memaksakan salah satu
   dari 4 matra untuk berita yang sebenarnya lintas-domain (latihan gabungan
   tiga matra) atau kebijakan industri pertahanan umum, lalu mengarang alasan
   yang terdengar meyakinkan. Lihat AI/summarizer/schema.py.

2. `Berita.status_ai` — kolom baru. Alasan: kuota Gemini free tier terbukti
   20 request/hari (~10 artikel), sedangkan target pilot 20-30 berita. Jadi
   satu batch PASTI terpotong lintas hari, dan crawler harus bisa melanjutkan
   dari yang belum diproses. Tanpa kolom ini tidak ada cara tahu mana yang
   tertinggal.

3. `Klasifikasi.relevan` + `alasan_klasifikasi` — kolom baru. Alasan: pipeline
   AI menghasilkan keputusan relevan/tidak, dan berita yang ditolak filter
   tetap disimpan (tidak dibuang diam-diam) supaya bisa diaudit kenapa suatu
   berita tidak muncul di dashboard. Untuk sistem OSINT, "kenapa ini TIDAK
   ada" sama pentingnya dengan "kenapa ini ada".

4. `Klasifikasi.matra_ai` + `dikoreksi_oleh` + `dikoreksi_pada` — kolom baru.
   Alasan: brief bagian 10 meminta confusion matrix untuk klasifikasi matra,
   yang mensyaratkan pasangan (label manusia, prediksi mesin) tersimpan
   berdampingan. Rancangan awal hanya punya satu kolom `matra`, sehingga
   begitu admin mengoreksi label yang salah, prediksi yang salah itu — justru
   data yang ingin diukur — ikut terhapus. Sekarang `matra` adalah label final
   yang dipakai dashboard, `matra_ai` menyimpan prediksi AI apa adanya, dan
   dua kolom sisanya mencatat siapa yang mengoreksi serta kapan.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

MATRA_VALID = ("darat", "laut", "udara", "siber", "lintas-matra")
BENTUK_VALID = (
    "latihan-bersama",
    "pengadaan-alutsista",
    "perjanjian-pertahanan",
    "pengembangan-domestik",
    "lainnya",
)
TIER_VALID = ("Resmi", "Spesialis Pertahanan", "Media Umum")
ASAL_INPUT_VALID = ("crawler", "admin_input")
STATUS_AI_VALID = ("menunggu", "selesai", "gagal", "dilewati")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="admin")


class Negara(Base):
    __tablename__ = "negara"

    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(100), unique=True)
    kode_iso: Mapped[str] = mapped_column(String(3), unique=True)
    koordinat_lat: Mapped[float] = mapped_column(Float)
    koordinat_lng: Mapped[float] = mapped_column(Float)

    # Ringkasan konteks kerja sama militer dengan Indonesia — ditampilkan saat
    # hover negara di globe. Isinya kurasi manusia (brief bagian 3), bukan
    # keluaran AI, jadi tidak ikut berubah tiap kali pipeline dijalankan.
    #
    # Id poligon world-atlas yang dipakai globe SENGAJA tidak disimpan di sini:
    # itu detail render milik satu pustaka frontend, bukan fakta tentang
    # negaranya. Frontend memetakannya sendiri dari kode_iso.
    konteks: Mapped[str | None] = mapped_column(Text, nullable=True)


class Sumber(Base):
    __tablename__ = "sumber"

    id: Mapped[int] = mapped_column(primary_key=True)
    nama_media: Mapped[str] = mapped_column(String(150), unique=True)
    negara_asal: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tier_kredibilitas: Mapped[str] = mapped_column(String(30))
    url_rss: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Jejak kepatuhan etika (brief bagian 4). Diisi manual saat sumber
    # diverifikasi, bukan otomatis — pengecekan robots.txt/ToS adalah
    # keputusan manusia, bukan sesuatu yang boleh disimpulkan skrip.
    robots_dicek_pada: Mapped[date | None] = mapped_column(Date, nullable=True)
    catatan_kepatuhan: Mapped[str | None] = mapped_column(Text, nullable=True)

    berita: Mapped[list[Berita]] = relationship(back_populates="sumber")

    __table_args__ = (
        CheckConstraint(
            "tier_kredibilitas IN ('Resmi', 'Spesialis Pertahanan', 'Media Umum')",
            name="ck_sumber_tier",
        ),
    )


class Berita(Base):
    __tablename__ = "berita"

    id: Mapped[int] = mapped_column(primary_key=True)
    judul: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    tanggal_terbit: Mapped[date | None] = mapped_column(Date, nullable=True)
    tanggal_crawl: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    teks_mentah: Mapped[str] = mapped_column(Text)
    bahasa: Mapped[str | None] = mapped_column(String(10), nullable=True)

    sumber_id: Mapped[int | None] = mapped_column(ForeignKey("sumber.id"), nullable=True)
    hash_dedup: Mapped[str] = mapped_column(String(64), unique=True, index=True)

    asal_input: Mapped[str] = mapped_column(String(20), default="crawler")
    ditambahkan_oleh: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    # Antrian pemrosesan AI — lihat penyimpangan #2 di docstring modul.
    status_ai: Mapped[str] = mapped_column(String(20), default="menunggu", index=True)
    catatan_status: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Jejak kata kunci yang memicu filter_negara.py saat ingest. Kolom
    # TERPISAH dari catatan_status — ditemukan lewat review manual bahwa
    # proses_ai() menimpa catatan_status dengan status AI, menghapus jejak
    # kenapa berita ini lolos filter negara. Untuk audit presisi filter,
    # info itu harus tetap ada meski pemrosesan AI sudah selesai.
    catatan_filter: Mapped[str | None] = mapped_column(Text, nullable=True)

    sumber: Mapped[Sumber | None] = relationship(back_populates="berita")
    ringkasan: Mapped[RingkasanBerita | None] = relationship(
        back_populates="berita", cascade="all, delete-orphan", uselist=False
    )
    klasifikasi: Mapped[Klasifikasi | None] = relationship(
        back_populates="berita", cascade="all, delete-orphan", uselist=False
    )

    __table_args__ = (
        CheckConstraint(
            "asal_input IN ('crawler', 'admin_input')", name="ck_berita_asal_input"
        ),
        CheckConstraint(
            "status_ai IN ('menunggu', 'selesai', 'gagal', 'dilewati')",
            name="ck_berita_status_ai",
        ),
    )


class BeritaNegara(Base):
    __tablename__ = "berita_negara"

    berita_id: Mapped[int] = mapped_column(
        ForeignKey("berita.id", ondelete="CASCADE"), primary_key=True
    )
    negara_id: Mapped[int] = mapped_column(ForeignKey("negara.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))  # 'pelaku' | 'terlibat'


class RingkasanBerita(Base):
    """Pemetaan 1:1 dari HasilAnalisis (AI/summarizer/schema.py).

    Kolom what/who/when/where/why/how TIDAK ditampilkan literal ke user —
    dipakai untuk filtering, pencarian entitas, dan evaluasi rubrik akurasi
    (brief bagian 6). Yang tampil ke user hanya `ringkasan_inti`.
    """

    __tablename__ = "ringkasan_berita"

    berita_id: Mapped[int] = mapped_column(
        ForeignKey("berita.id", ondelete="CASCADE"), primary_key=True
    )

    # "when" adalah reserved word di SQL — SQLAlchemy meng-quote otomatis,
    # tapi ditulis eksplisit di sini supaya tidak jadi kejutan saat query manual.
    what: Mapped[str | None] = mapped_column(Text, nullable=True)
    who: Mapped[str | None] = mapped_column(Text, nullable=True)
    when: Mapped[str | None] = mapped_column("when", Text, nullable=True)
    where: Mapped[str | None] = mapped_column(Text, nullable=True)
    why: Mapped[str | None] = mapped_column(Text, nullable=True)
    how: Mapped[str | None] = mapped_column(Text, nullable=True)

    ringkasan_inti: Mapped[str] = mapped_column(Text)
    dihasilkan_pada: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    model_versi: Mapped[str] = mapped_column(String(120))

    berita: Mapped[Berita] = relationship(back_populates="ringkasan")


class Klasifikasi(Base):
    __tablename__ = "klasifikasi"

    berita_id: Mapped[int] = mapped_column(
        ForeignKey("berita.id", ondelete="CASCADE"), primary_key=True
    )
    matra: Mapped[str] = mapped_column(String(20), index=True)

    # Bentuk kerja sama (brief bagian 2). Nullable karena baris yang sudah
    # diproses SEBELUM kolom ini ada tidak punya nilainya — dan memprosesnya
    # ulang berarti membuang hasil AI yang sudah benar hanya demi satu field.
    bentuk: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)

    # Prediksi matra ASLI dari AI, disimpan berdampingan dengan `matra`.
    #
    # `matra` adalah label FINAL yang dipakai dashboard; kalau admin mengoreksi
    # lewat panel, yang berubah hanya `matra`. Prediksi AI tetap utuh di sini
    # supaya pasangan (label manusia, prediksi mesin) bisa dipakai menyusun
    # confusion matrix pada evaluasi (brief bagian 10). Kalau prediksi ditimpa
    # begitu saja, setiap koreksi admin justru MENGHAPUS bukti kesalahan yang
    # ingin diukur.
    #
    # Nullable karena baris yang diproses sebelum kolom ini ada tidak punya
    # nilainya; baris lama diisi ulang = matra saat migrasi, karena seluruhnya
    # memang keluaran AI yang belum pernah dikoreksi.
    matra_ai: Mapped[str | None] = mapped_column(String(20), nullable=True)
    dikoreksi_oleh: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    dikoreksi_pada: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    confidence_score: Mapped[float] = mapped_column(Float)

    # Lihat penyimpangan #3 di docstring modul.
    relevan: Mapped[bool] = mapped_column(default=True, index=True)
    alasan_klasifikasi: Mapped[str | None] = mapped_column(Text, nullable=True)

    berita: Mapped[Berita] = relationship(back_populates="klasifikasi")

    __table_args__ = (
        CheckConstraint(
            "matra IN ('darat', 'laut', 'udara', 'siber', 'lintas-matra')",
            name="ck_klasifikasi_matra",
        ),
        CheckConstraint(
            "matra_ai IS NULL OR matra_ai IN ('darat', 'laut', 'udara', "
            "'siber', 'lintas-matra')",
            name="ck_klasifikasi_matra_ai",
        ),
        CheckConstraint(
            "bentuk IS NULL OR bentuk IN ('latihan-bersama', "
            "'pengadaan-alutsista', 'perjanjian-pertahanan', "
            "'pengembangan-domestik', 'lainnya')",
            name="ck_klasifikasi_bentuk",
        ),
        CheckConstraint(
            "confidence_score >= 0.0 AND confidence_score <= 1.0",
            name="ck_klasifikasi_confidence",
        ),
    )


class EntitasAlutsista(Base):
    __tablename__ = "entitas_alutsista"

    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(150))
    jenis: Mapped[str | None] = mapped_column(String(80), nullable=True)
    negara_asal: Mapped[str | None] = mapped_column(String(100), nullable=True)

    __table_args__ = (UniqueConstraint("nama", name="uq_entitas_nama"),)


KANDIDAT_STATUS_VALID = ("baru", "dipromosikan", "ditolak", "duplikat")


class KandidatBerita(Base):
    """Petunjuk berita dari GDELT: judul + tautan, TANPA teks artikel.

    TABEL TERPISAH DARI `berita`, DAN ITU DISENGAJA.

    Godaan yang jelas adalah menyimpannya sebagai baris `berita` ber-status_ai
    'dilewati' — nilai itu sudah sah di STATUS_AI_VALID dan tidak akan tersentuh
    proses_ai(). Ditolak karena tiga akibatnya:

    1. Melanggar invarian yang dipegang proyek ini sejak sumber_pilot.py —
       satu baris di `berita` berarti teks penuhnya ada. Invarian itu dibayar
       mahal dengan sempat melewatkan tiga feed selama satu iterasi penuh.
    2. `/api/meta` menghitung total_berita dari SELURUH baris tanpa filter,
       jadi halaman "Tentang Data" — yang justru ada untuk kejujuran data —
       akan melaporkan ratusan berita yang teksnya tidak pernah ada.
    3. `POST /api/admin/berita/{id}/proses-ulang` berlaku untuk status apa pun.
       Satu klik admin akan menjalankan AI atas teks kosong dan menyimpan
       ringkasan karangan sebagai data yang sah.

    Kandidat naik jadi `berita` hanya setelah teksnya benar-benar didapat:
    otomatis lewat fetcher_artikel.py untuk domain yang sudah diverifikasi,
    atau ditempel manual oleh admin lewat form yang sudah ada.
    """

    __tablename__ = "kandidat_berita"

    id: Mapped[int] = mapped_column(primary_key=True)
    judul: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)

    # Bentuk URL yang sudah dinormalkan, dipakai untuk dedup. Disimpan
    # terpisah dari `url` karena yang asli tetap dibutuhkan untuk dibuka
    # manusia — parameter pelacaknya kadang bagian dari tautan yang sah.
    url_kanonik: Mapped[str] = mapped_column(String(500), unique=True, index=True)
    domain: Mapped[str] = mapped_column(String(200), index=True)
    tanggal_terbit: Mapped[date | None] = mapped_column(Date, nullable=True)
    bahasa: Mapped[str | None] = mapped_column(String(10), nullable=True)

    # Negara PENERBIT menurut GDELT. Metadata saja — tidak pernah dipakai
    # sebagai bukti negara subjek. Lihat catatan di fetcher_gdelt.py.
    negara_sumber: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Jejak audit: kueri yang menemukannya, dan negara yang dituju kueri itu.
    # Padanan `catatan_filter` untuk kandidat — tanpanya tidak ada cara
    # menjawab "kenapa petunjuk ini ada di sini".
    kueri: Mapped[str] = mapped_column(Text)
    kode_negara_diminta: Mapped[str] = mapped_column(String(3), index=True)

    # Hasil cocok_negara() atas JUDUL saja. Selisihnya terhadap
    # kode_negara_diminta adalah bahan verifikasi kata kunci: petunjuk yang
    # diminta untuk AUS tapi terkonfirmasi FRA menunjuk dirinya sendiri
    # sebagai calon false positive.
    kode_negara_terkonfirmasi: Mapped[str | None] = mapped_column(
        String(3), nullable=True
    )
    pemicu: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(String(20), default="baru", index=True)
    berita_id: Mapped[int | None] = mapped_column(
        ForeignKey("berita.id"), nullable=True
    )
    ditemukan_pada: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    catatan: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('baru', 'dipromosikan', 'ditolak', 'duplikat')",
            name="ck_kandidat_status",
        ),
    )


class LogCrawl(Base):
    """Jejak tiap eksekusi job terjadwal. Dua guna sekaligus.

    (a) PENJAGA BATAS LAJU. Jadwal cron tidak menegakkan apa pun: proses yang
        dijalankan ulang lima kali sehari akan meng-crawl lima kali, dan brief
        bagian 4 mensyaratkan 1x per hari per sumber. Yang menegakkannya adalah
        pemeriksaan terhadap tabel ini, bukan jadwalnya.
    (b) BUKTI KEPATUHAN. Pertanyaan "kapan saja sistem ini menyentuh sumber
        luar" terjawab dari tabel, bukan dari ingatan.

    Alternatif yang ditolak: menurunkannya dari max(berita.tanggal_crawl).
    Itu gagal terbuka — sapuan yang tidak menghasilkan berita baru tidak
    memperbarui apa pun, sehingga penjaganya justru membolehkan crawl kedua.
    """

    __tablename__ = "log_crawl"

    id: Mapped[int] = mapped_column(primary_key=True)
    nama_job: Mapped[str] = mapped_column(String(50), index=True)
    dimulai: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    selesai: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    berhasil: Mapped[bool] = mapped_column(default=False)
    ringkasan: Mapped[str | None] = mapped_column(Text, nullable=True)


class BeritaEntitas(Base):
    __tablename__ = "berita_entitas"

    berita_id: Mapped[int] = mapped_column(
        ForeignKey("berita.id", ondelete="CASCADE"), primary_key=True
    )
    entitas_id: Mapped[int] = mapped_column(
        ForeignKey("entitas_alutsista.id"), primary_key=True
    )
