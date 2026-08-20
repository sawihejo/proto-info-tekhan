"""Skema Pydantic untuk request/response API.

BUKAN skema yang dikirim ke model AI — itu urusan AI/summarizer/schema.py.
Keduanya sengaja dipisah walau sebagian field mirip, karena tujuannya beda:
yang ini kontrak API publik, yang di AI/ kontrak dengan LLM. Menggabungkannya
berarti perubahan prompt bisa diam-diam mengubah bentuk API.

Bentuk response sengaja DIRATAKAN (flat) dibanding struktur tabelnya: frontend
menampilkan satu kartu berita berisi judul, media, negara, matra, dan ringkasan
sekaligus, jadi memaksanya menggabungkan empat objek bersarang hanya
memindahkan kerja join ke sisi klien tanpa manfaat.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class NegaraOut(BaseModel):
    """Negara yang dipantau. `konteks` dipakai saat hover globe."""

    model_config = ConfigDict(from_attributes=True)

    kode: str
    nama: str
    lat: float
    lng: float
    konteks: str | None = None


class RingkasanOut(BaseModel):
    """Unsur faktual + ringkasan inti.

    Field what..how TIDAK ditampilkan literal ke user (brief bagian 6) — ikut
    dikirim karena halaman detail memakainya untuk panel "rincian per unsur"
    yang bisa dibuka, dan evaluasi rubrik membutuhkannya.
    """

    what: str | None = None
    who: str | None = None
    when: str | None = None
    where: str | None = None
    why: str | None = None
    how: str | None = None

    ringkasan_inti: str
    model_versi: str
    dihasilkan_pada: datetime


class BeritaRingkasOut(BaseModel):
    """Bentuk untuk daftar/peta.

    Awalnya ringkasan SENGAJA tidak disertakan di sini, dengan alasan endpoint
    daftar tidak perlu mengirim ratusan paragraf. Alasan itu keliru untuk
    frontend ini: dashboard menahan seluruh berita di memori dan menampilkan
    panel detail dari daftar yang sama, tanpa pernah memanggil /berita/{id} —
    sehingga panel ringkasannya selalu kosong.

    Jadi ringkasan ikut dikirim. Dengan puluhan berita, ongkosnya sepele.
    Kalau dataset nanti tumbuh sampai ribuan, yang perlu dilakukan adalah
    memaginasi daftar DAN membuat frontend memanggil endpoint detail saat
    berita dipilih — bukan sekadar mengosongkan field ini lagi.
    """

    id: int
    judul: str
    url: str
    tanggal_terbit: date | None = None
    tanggal_crawl: datetime
    bahasa: str | None = None

    nama_media: str | None = None
    tier: str | None = None

    negara_kode: str | None = None
    negara_terlibat: list[str] = []

    matra: str | None = None
    bentuk: str | None = None
    confidence: float | None = None
    relevan: bool | None = None

    # Prediksi AI asli, dikirim berdampingan dengan `matra` supaya halaman
    # detail bisa menampilkan "label admin X, prediksi AI Y" saat keduanya
    # berbeda. Frontend sudah punya tampilannya; sebelum ini field-nya selalu
    # kosong karena API tidak pernah mengirimkannya.
    matra_ai: str | None = None

    asal_input: str
    ditambahkan_oleh: str | None = None
    entitas: list[str] = []
    ringkasan: RingkasanOut | None = None


class BeritaDetailOut(BeritaRingkasOut):
    """Bentuk untuk halaman detail — menambah jejak audit klasifikasi."""

    alasan_klasifikasi: str | None = None

    # Jejak kata kunci yang memicu filter negara. Ditampilkan di halaman
    # "Tentang Data" sebagai transparansi kenapa berita ini masuk (brief
    # bagian 4) — untuk sistem OSINT, "kenapa ini ada" perlu bisa ditelusuri.
    catatan_filter: str | None = None


class SumberOut(BaseModel):
    """Satu sumber berita beserta jejak kepatuhannya.

    `robots_dicek_pada` dan `catatan_kepatuhan` sudah lama ada sebagai kolom
    (brief bagian 4) tetapi tidak pernah ditampilkan ke siapa pun. Keduanya
    ikut dikirim di sini karena halaman "Tentang Data" itulah tempat yang
    seharusnya: jejak kepatuhan yang tidak pernah terbaca tidak menjalankan
    fungsi transparansi apa pun.

    `jumlah_berita` sengaja ikut, termasuk ketika nilainya nol. Sumber yang
    terdaftar tapi belum menghasilkan apa pun adalah fakta tentang keadaan
    sistem, bukan sesuatu yang perlu disembunyikan dari tabel.
    """

    nama_media: str
    tier_kredibilitas: str
    negara_asal: str | None = None
    url_rss: str | None = None
    robots_dicek_pada: date | None = None
    catatan_kepatuhan: str | None = None
    jumlah_berita: int


class HitungNegaraOut(BaseModel):
    """Satu batang heatmap: berapa berita per negara pada filter aktif."""

    kode: str
    nama: str
    jumlah: int


class StatistikOut(BaseModel):
    """Angka ringkas untuk kartu statistik dashboard."""

    total_berita: int
    negara_aktif: int
    per_negara: list[HitungNegaraOut]
    per_matra: dict[str, int]
    per_bentuk: dict[str, int]


class MetaDataOut(BaseModel):
    """Untuk halaman "Tentang Data" (brief bagian 4)."""

    total_berita: int
    total_sumber: int
    crawl_terakhir: datetime | None = None
    rentang_terbit: dict[str, date | None]
    per_status_ai: dict[str, int]
    per_asal_input: dict[str, int]
    model_versi_terpakai: list[str]


# ---------------------------------------------------------------------------
# Admin (brief bagian 8-9) — endpoint tulis, semuanya butuh token
# ---------------------------------------------------------------------------


class LoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    """Token dikirim di body, bukan cookie.

    Alasannya praktis: frontend Next.js memanggil API dari origin berbeda, dan
    cookie lintas-origin memerlukan SameSite=None + HTTPS — syarat yang tidak
    dipenuhi lingkungan pengembangan lokal (http://localhost).
    """

    token: str
    kedaluwarsa: datetime
    username: str
    role: str


class BeritaMasukIn(BaseModel):
    """Form tambah berita manual (brief bagian 8).

    `matra` dan `bentuk` di sini adalah label ACUAN dari admin, bukan hasil
    akhir: teks tetap dikirim ke pipeline AI yang sama dengan crawler. Kalau
    keduanya berbeda, label admin yang dipakai untuk tampilan dan prediksi AI
    disimpan berdampingan sebagai bahan confusion matrix.
    """

    judul: str = Field(min_length=5)
    teks: str = Field(min_length=50, description="Teks berita yang dikirim ke AI")
    nama_media: str = Field(min_length=2)
    tier: str
    url: str | None = None
    tanggal_terbit: date | None = None
    negara_kode: str = Field(min_length=3, max_length=3)
    negara_terlibat: list[str] = []
    matra: str
    bentuk: str


class BeritaSuntingIn(BaseModel):
    """Perubahan parsial. Field yang tidak dikirim tidak diubah.

    Dibedakan dari BeritaMasukIn karena menyunting TIDAK boleh mengubah teks
    mentah: teks itulah masukan yang menghasilkan ringkasan yang sudah ada, dan
    mengubahnya diam-diam membuat ringkasan tidak lagi mencerminkan sumbernya.
    Untuk mengganti teks, hapus lalu masukkan ulang.
    """

    judul: str | None = None
    nama_media: str | None = None
    tier: str | None = None
    url: str | None = None
    tanggal_terbit: date | None = None
    negara_kode: str | None = None
    matra: str | None = None
    bentuk: str | None = None


class AntreanItemOut(BaseModel):
    """Satu baris pada panel antrean — berita yang belum/gagal diproses."""

    id: int
    judul: str
    status_ai: str
    catatan_status: str | None = None
    asal_input: str
    nama_media: str | None = None
    tanggal_crawl: datetime


class AntreanOut(BaseModel):
    per_status: dict[str, int]
    item: list[AntreanItemOut]


class StatusProsesOut(BaseModel):
    """Balasan polling saat menunggu pipeline AI selesai."""

    id: int
    status_ai: str
    catatan_status: str | None = None
    selesai: bool
    berita: BeritaDetailOut | None = None
