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
    JSON,
    Boolean,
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

# Doktrin TNI: matra hanya berarti tiga angkatan. Sebelumnya "siber" dan
# "lintas-matra" disamakan sebagai matra keempat/kelima, kelemahan
# konseptual yang melemahkan ketepatan istilah di laporan. Dipisah menjadi
# dua himpunan terpisah (lihat KATEGORI_TAMBAHAN_VALID).
MATRA_VALID = ("darat", "laut", "udara")
# Kategori non-doktrinal, bukan matra. "siber": domain siber, tidak terikat
# satu angkatan. "lintas-matra": operasi/latihan gabungan sungguh melibatkan
# minimal 2 angkatan sekaligus (bukan sekadar tidak jelas angkatannya).
# "kebijakan-umum": berita kebijakan/anggaran/perjanjian/industri pertahanan
# tanpa domain operasional spesifik, nilai baru, dipisah dari "lintas-matra"
# lama yang dulu memuat dua arti sekaligus (lihat AI/summarizer/prompts.py).
KATEGORI_TAMBAHAN_VALID = ("siber", "lintas-matra", "kebijakan-umum")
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
STATUS_LAPORAN_VALID = ("selesai", "gagal")
# pengguna: baca saja. pengelola: tambah/sunting/proses ulang berita.
# admin: semua itu, plus hapus permanen dan manajemen akun (lihat auth.py
# butuh_peran() dan routers/akun.py).
ROLE_VALID = ("pengguna", "pengelola", "admin")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    # Default "pengguna", BUKAN "admin": akun yang dibuat tanpa menyebut peran
    # secara eksplisit harus mendapat hak paling kecil, bukan paling besar.
    role: Mapped[str] = mapped_column(String(20), default="pengguna")
    # Akun dinonaktifkan, bukan dihapus: Berita.ditambahkan_oleh dan
    # Klasifikasi.dikoreksi_oleh menunjuk ke baris ini lewat foreign key,
    # jadi menghapus user akan memutus jejak siapa memasukkan/mengoreksi
    # berita yang sudah terlanjur ada.
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    # Pencabutan token sisi server (brief keamanan sesi, 29 September 2026).
    # Dimasukkan ke klaim JWT saat token diterbitkan (auth.py::buat_token);
    # dicocokkan tiap request terhadap nilai baris ini
    # (auth.py::pengguna_saat_ini). Dinaikkan satu angka saat logout, ganti
    # password, atau akun dinonaktifkan/diturunkan perannya oleh admin —
    # token lama langsung tidak sah lagi walau `exp`-nya belum lewat, tanpa
    # perlu tabel blacklist terpisah.
    versi_token: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        CheckConstraint(
            "role IN ('pengguna', 'pengelola', 'admin')", name="ck_users_role"
        ),
    )


class PercobaanLogin(Base):
    """Jejak tiap percobaan login (brief keamanan sesi, 29 September 2026).

    Dipakai auth.py::login untuk membatasi 5 kali gagal per username dalam
    15 menit. Baris di sini TIDAK pernah dihapus otomatis oleh endpoint
    login — jendela 15 menit sudah membuat baris lama berhenti dihitung
    dengan sendirinya; pembersihan baris lama (kalau diperlukan suatu saat)
    jadi bagian job retensi terjadwal, bukan tugas jalur login.

    Disimpan di tabel, bukan memori proses: proses backend bisa direstart
    kapan saja (deploy, crash), dan penghitung di memori akan reset ke nol
    tiap kali itu terjadi — pintu belakang bagi siapa pun yang mengetahui
    pola restart server.
    """

    __tablename__ = "percobaan_login"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), index=True)
    dicoba_pada: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    berhasil: Mapped[bool] = mapped_column(Boolean, default=False)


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

    # Nullable sejak retensi bertingkat (brief keamanan sesi & retensi data,
    # 29 September 2026, crawler/retensi.py) — teks penuh DIKOSONGKAN untuk
    # berita lama, bukan barisnya yang dihapus: ringkasan, klasifikasi,
    # negara, dan entitas tetap utuh, dan teks aslinya selalu bisa dibuka
    # lewat `url`. `teks_diarsipkan_pada` NULL berarti teks masih utuh;
    # terisi berarti sudah dikosongkan (dan KAPAN) oleh job retensi.
    teks_mentah: Mapped[str | None] = mapped_column(Text, nullable=True)
    teks_diarsipkan_pada: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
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
    # Nullable: tepat satu dari matra/kategori_tambahan harus terisi (lihat
    # CheckConstraint ck_klasifikasi_satu_klasifikasi di bawah). Sebelum
    # taksonomi dipisah, kolom ini wajib terisi dan bisa berisi "siber"/
    # "lintas-matra" — itulah yang diperbaiki di sini.
    matra: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)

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

    # Pasangan kolom kategori_tambahan/kategori_tambahan_ai mengikuti alasan
    # yang SAMA PERSIS dengan matra/matra_ai di atas (label final vs prediksi
    # AI mentah untuk confusion matrix) — bedanya cuma ranah nilai: siber,
    # lintas-matra, atau kebijakan-umum, bukan matra.
    kategori_tambahan: Mapped[str | None] = mapped_column(
        String(20), nullable=True, index=True
    )
    kategori_tambahan_ai: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )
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
            "matra IS NULL OR matra IN ('darat', 'laut', 'udara')",
            name="ck_klasifikasi_matra",
        ),
        CheckConstraint(
            "matra_ai IS NULL OR matra_ai IN ('darat', 'laut', 'udara')",
            name="ck_klasifikasi_matra_ai",
        ),
        CheckConstraint(
            "kategori_tambahan IS NULL OR kategori_tambahan IN "
            "('siber', 'lintas-matra', 'kebijakan-umum')",
            name="ck_klasifikasi_kategori_tambahan",
        ),
        # Tepat satu dari matra/kategori_tambahan terisi untuk baris yang
        # sudah selesai diklasifikasi — tidak pernah dua-duanya, tidak
        # pernah dua-duanya kosong. Postgres != atas boolean adalah XOR.
        CheckConstraint(
            "(matra IS NOT NULL) != (kategori_tambahan IS NOT NULL)",
            name="ck_klasifikasi_satu_klasifikasi",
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


def pisah_klasifikasi_operasi(nilai: str) -> tuple[str | None, str | None]:
    """(matra, kategori_tambahan) dari satu nilai gabungan 6-kemungkinan.

    AI dan admin (input manual) tetap membuat SATU keputusan dari enam nilai
    yang mungkin (darat/laut/udara/siber/lintas-matra/kebijakan-umum) —
    fungsi inilah titik tunggal yang memutuskan kolom mana yang menyimpannya,
    supaya logika pemisahan tidak terduplikasi di beberapa endpoint.
    """
    if nilai in MATRA_VALID:
        return nilai, None
    if nilai in KATEGORI_TAMBAHAN_VALID:
        return None, nilai
    raise ValueError(f"Nilai klasifikasi operasi tidak dikenal: {nilai!r}")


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
       mahal dengan sempat melewatkan tiga feed selama satu siklus penuh.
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


class LaporanMingguan(Base):
    """Satu baris per minggu (Senin-Minggu), berbasis `tanggal_terbit`.

    BUKAN turunan `tanggal_crawl` — atasan meminta periode dihitung dari
    kapan berita rilis di sumber, sama seperti heatmap/filter tanggal
    lainnya. `periode_mulai` dijadikan unique supaya job mingguan idempotent:
    re-run untuk minggu yang sama menimpa baris lama, tidak menduplikasi.

    `ringkasan_ai`/`saran_ai` adalah simpulan KESELURUHAN, disintesis dari
    TIGA ringkasan per matra di `per_matra` PLUS tiga ringkasan kategori
    tambahan di `per_kategori_tambahan` (roll-up, enam total), bukan lagi
    dari sampel mentah artikel terbaru. Lihat AI/summarizer/laporan_mingguan.py.
    Sebelum ini keseluruhan disintesis langsung dari sampel ~21-25 artikel
    terbaru (anggaran karakter), yang pada data nyata 17-24 Agustus 2026
    hanya mencakup ~20% berita minggu itu — timpang antar matra karena
    seleksinya terbaru-dulu tanpa penyeimbangan. Roll-up dari ringkasan per
    matra (yang masing-masing punya anggaran karakternya sendiri, sehingga
    cakupannya jauh lebih tinggi) memperbaiki ini tanpa membuang pemisahan
    AI/SQL yang sudah ada.

    `per_matra`: dict berkunci nilai MATRA_VALID (darat/laut/udara),
    `per_kategori_tambahan`: dict berkunci nilai KATEGORI_TAMBAHAN_VALID
    (siber/lintas-matra/kebijakan-umum) — dua dict terpisah, bukan satu,
    karena kategori tambahan BUKAN matra (lihat komentar MATRA_VALID di
    app/models.py). Salah satu kunci bisa hilang kalau minggu itu benar-benar
    nol berita untuk kategori itu. Bentuk tiap nilai SAMA di kedua dict
    (lihat LaporanMatraOut di app/schemas.py):
        {"jumlah_berita": int, "top_alutsista": [{"nama","jumlah"}, ...],
         "ringkasan_ai": str|None, "saran_ai": [str]|None,
         "status": "selesai"|"gagal", "catatan_status": str|None}
    Kategori dengan berita sangat sedikit (mis. siber) TETAP diringkas apa
    adanya, bukan disembunyikan di bawah ambang — sejalan dengan prinsip
    produk "kejujuran data mengalahkan kesan lengkap" (PRODUCT.md).

    `status`/`catatan_status` meniru pola `Berita.status_ai`/`catatan_status`:
    kegagalan sintesis AI tercatat di baris ini alih-alih membuat job mati
    diam-diam tanpa jejak. Sekarang mengacu ke hasil ROLL-UP; kegagalan pada
    satu matra saja tidak menggagalkan matra lain maupun roll-up-nya
    (roll-up mensintesis dari matra yang berhasil saja).
    """

    __tablename__ = "laporan_mingguan"

    id: Mapped[int] = mapped_column(primary_key=True)
    periode_mulai: Mapped[date] = mapped_column(Date, unique=True, index=True)
    periode_selesai: Mapped[date] = mapped_column(Date)

    jumlah_berita: Mapped[int] = mapped_column(Integer, default=0)
    # List[{"nama": str, "jumlah": int}], sudah terurut menurun. JSON generik
    # (bukan JSONB Postgres eksplisit) supaya kode ini tidak terikat satu
    # dialek — sqlite dipakai di test suite (backend/tests/conftest.py).
    top_alutsista: Mapped[list] = mapped_column(JSON, default=list)

    # Rincian per matra (darat/laut/udara) — lihat docstring kelas di atas
    # untuk bentuknya. default=dict, BUKAN nullable=True: baris lama
    # (pra-fitur ini) diisi ulang lewat re-run `laporan-mingguan`, bukan
    # dibiarkan None yang harus dicek di semua pemanggil.
    per_matra: Mapped[dict] = mapped_column(JSON, default=dict)
    # Rincian per kategori tambahan (siber/lintas-matra/kebijakan-umum) —
    # struktur sama persis per_matra, dipisah karena bukan matra.
    per_kategori_tambahan: Mapped[dict] = mapped_column(JSON, default=dict)

    ringkasan_ai: Mapped[str | None] = mapped_column(Text, nullable=True)
    saran_ai: Mapped[list | None] = mapped_column(JSON, nullable=True)
    model_versi: Mapped[str | None] = mapped_column(String(120), nullable=True)

    status: Mapped[str] = mapped_column(String(20), default="selesai")
    catatan_status: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Lampiran format Nota Dinas ("Hasil Analisis Intelijen Teknologi
    # Pertahanan") -- ditambahkan atas permintaan atasan, terpisah dari
    # ringkasan_ai/saran_ai/per_matra di atas karena strukturnya beda:
    # bukan simpulan lintas-kategori, melainkan satu topik unggulan PER
    # MATRA (bukan seluruh berita minggu itu) dengan struktur baku
    # Fakta/Kelebihan/Kekurangan/Perbandingan/Benefit, lalu Kesimpulan+Saran
    # per topik. Nullable, bukan default=dict: baris ARSIP dari sebelum
    # fitur ini tidak punya lampiran, dan itu harus terlihat beda dari
    # "topik minggu ini nol", bukan disamakan sebagai dict kosong.
    #
    # Bentuknya (lihat backend/crawler/laporan_mingguan.py::susun_lampiran()):
    #   {
    #     "status": "selesai" | "gagal" | "sebagian",
    #     "catatan_status": str | None,
    #     "dibuat_pada": str (ISO),
    #     "model_versi": str | None,
    #     "per_matra": {
    #       "darat": {
    #         "topik": str | None,       # nama alutsista/isu unggulan, None = nol berita
    #         "jumlah_berita": int,
    #         "fakta": [str],
    #         "kelebihan": [str],
    #         "kekurangan": [str],
    #         "perbandingan": [str],
    #         "benefit": [str],
    #         "kesimpulan": str | None,
    #         "saran": str | None,
    #         "status": "selesai" | "gagal",
    #         "catatan_status": str | None,
    #       },
    #       "laut": {...}, "udara": {...},
    #     },
    #   }
    lampiran: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    __table_args__ = (
        CheckConstraint(
            "status IN ('selesai', 'gagal')", name="ck_laporan_mingguan_status"
        ),
    )
