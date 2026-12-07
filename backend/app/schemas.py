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

    # Pasangan kategori_tambahan/kategori_tambahan_ai mengikuti alasan yang
    # SAMA PERSIS dengan matra/matra_ai di atas, untuk siber/lintas-matra/
    # kebijakan-umum — kategori non-doktrinal, BUKAN matra (lihat
    # app/models.py::KATEGORI_TAMBAHAN_VALID). Tepat satu dari matra/
    # kategori_tambahan terisi untuk baris yang sudah diklasifikasi.
    kategori_tambahan: str | None = None
    kategori_tambahan_ai: str | None = None

    asal_input: str
    ditambahkan_oleh: str | None = None
    entitas: list[str] = []
    ringkasan: RingkasanOut | None = None

    # Retensi data (brief keamanan sesi & retensi data, 29 September 2026):
    # None berarti teks penuh masih utuh; terisi berarti sudah dikosongkan
    # (crawler/retensi.py) — frontend memakainya untuk menampilkan
    # keterangan "teks asli diarsipkan" alih-alih mengasumsikan teks selalu
    # ada di server.
    teks_diarsipkan_pada: datetime | None = None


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


class JumlahBeritaOut(BaseModel):
    """Berapa berita layak tampil yang TERSIMPAN pada filter tertentu.

    Dipakai frontend untuk menyandingkan "yang dimuat" dengan "yang ada",
    supaya batas muat per permintaan tidak tampak seperti batas data.
    """

    jumlah: int
    per_asal: dict[str, int]


class StatistikOut(BaseModel):
    """Angka ringkas untuk kartu statistik dashboard."""

    total_berita: int
    negara_aktif: int
    per_negara: list[HitungNegaraOut]
    per_matra: dict[str, int]
    # Siber/lintas-matra/kebijakan-umum — kategori non-doktrinal, dihitung
    # terpisah dari per_matra karena bukan matra (app/models.py::
    # KATEGORI_TAMBAHAN_VALID).
    per_kategori_tambahan: dict[str, int]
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
    # Retensi data (brief keamanan sesi & retensi data, 29 September 2026):
    # berapa berita yang teks penuhnya sudah dikosongkan (crawler/retensi.py)
    # — halaman "Tentang Data" menampilkan ini secara terbuka, konsisten
    # dengan prinsip kejujuran data (angka yang membatasi cakupan tetap
    # ditampilkan, bukan disembunyikan).
    total_teks_diarsipkan: int = 0


# ---------------------------------------------------------------------------
# Panel monitoring mingguan — tren, ranking alutsista, ringkasan + saran AI
# ---------------------------------------------------------------------------


class TopAlutsistaOut(BaseModel):
    """Satu baris ranking: alutsista + jumlah berita yang menyebutnya."""

    nama: str
    jumlah: int


class LaporanMatraOut(BaseModel):
    """Rincian laporan mingguan untuk SATU matra ATAU SATU kategori
    tambahan — bentuknya identik untuk keduanya, lihat docstring
    `LaporanMingguan.per_matra`/`per_kategori_tambahan` di app/models.py.

    Bukan `from_attributes`: nilainya dibaca dari dict JSON
    (`LaporanMingguan.per_matra[matra]` atau
    `LaporanMingguan.per_kategori_tambahan[kategori]`), bukan dari atribut
    objek ORM.
    """

    jumlah_berita: int
    top_alutsista: list[TopAlutsistaOut]
    ringkasan_ai: str | None = None
    saran_ai: list[str] | None = None
    status: str
    catatan_status: str | None = None


class LampiranMatraOut(BaseModel):
    """Rincian lampiran Nota Dinas untuk SATU matra — lihat docstring
    `LaporanMingguan.lampiran` di app/models.py untuk bentuk sumbernya.

    Bukan `from_attributes`: dibaca dari `LaporanMingguan.lampiran["per_matra"][matra]`
    (dict JSON), sama seperti LaporanMatraOut untuk per_matra/per_kategori_tambahan.
    """

    topik: str | None = None
    jumlah_berita: int = 0
    fakta: list[str] = []
    kelebihan: list[str] = []
    kekurangan: list[str] = []
    perbandingan: list[str] = []
    benefit: list[str] = []
    kesimpulan: str | None = None
    saran: str | None = None
    status: str = "selesai"
    catatan_status: str | None = None


class LampiranOut(BaseModel):
    """Lampiran Nota Dinas penuh — None berarti belum pernah disusun
    (baris arsip sebelum fitur ini, atau susun_lampiran() belum berhasil
    sama sekali)."""

    status: str
    catatan_status: str | None = None
    dibuat_pada: str | None = None
    model_versi: str | None = None
    per_matra: dict[str, LampiranMatraOut] = {}


class LaporanMingguanOut(BaseModel):
    """Bentuk penuh satu laporan mingguan — untuk /mingguan/terbaru dan
    /mingguan/{periode}."""

    model_config = ConfigDict(from_attributes=True)

    periode_mulai: date
    periode_selesai: date
    jumlah_berita: int
    top_alutsista: list[TopAlutsistaOut]
    # Berkunci nilai MATRA_VALID (darat/laut/udara); matra yang nol berita
    # tetap ada sebagai kunci (lihat buat_laporan() di
    # crawler/laporan_mingguan.py), jadi dict ini selalu lengkap 3 kunci
    # untuk laporan yang dibuat sejak fitur ini ada. Baris ARSIP dari
    # sebelum fitur ini bisa berupa dict kosong.
    per_matra: dict[str, LaporanMatraOut] = {}
    # Sama seperti per_matra, tapi untuk KATEGORI_TAMBAHAN_VALID (siber/
    # lintas-matra/kebijakan-umum) — bukan matra, dipisah sengaja.
    per_kategori_tambahan: dict[str, LaporanMatraOut] = {}
    ringkasan_ai: str | None = None
    saran_ai: list[str] | None = None
    status: str
    catatan_status: str | None = None
    # Lampiran format Nota Dinas -- None sebelum fitur ini ada / belum
    # pernah tersusun, beda dari dict kosong (yang berarti sudah tersusun
    # tapi seluruh matra nol berita).
    lampiran: LampiranOut | None = None
    dibuat_pada: datetime


class LaporanMingguanRingkasOut(BaseModel):
    """Bentuk ringkas untuk daftar arsip /mingguan/riwayat — tanpa narasi
    penuh, supaya daftar N minggu tidak mengirim paragraf yang tidak
    ditampilkan sampai satu periode dipilih."""

    model_config = ConfigDict(from_attributes=True)

    periode_mulai: date
    periode_selesai: date
    jumlah_berita: int
    status: str


class TitikTrenMingguanOut(BaseModel):
    """Satu titik pada chart tren: volume berita relevan dalam satu minggu."""

    periode_mulai: date
    jumlah_berita: int


class TrenMingguanOut(BaseModel):
    titik: list[TitikTrenMingguanOut]


class NegaraSingkatOut(BaseModel):
    """kode + nama saja — untuk opsi filter, bukan tampilan globe/heatmap."""

    kode: str
    nama: str


class TitikTrenNegaraOut(BaseModel):
    """Satu titik mingguan: total DAN rincian per negara pelaku pada minggu
    itu, supaya chart bisa menampilkan garis "semua negara" berdampingan
    dengan garis negara yang difilter tanpa query terpisah."""

    periode_mulai: date
    total: int
    per_negara: dict[str, int]


class TrenNegaraOut(BaseModel):
    titik: list[TitikTrenNegaraOut]
    # Hanya negara yang benar-benar punya berita pada rentang minggu yang
    # diminta — bukan seluruh 11 negara terdaftar, supaya dropdown filter
    # tidak menampilkan pilihan yang pasti kosong.
    negara: list[NegaraSingkatOut]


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
    dipenuhi lingkungan pengembangan lokal (http://localhost). Frontend sendiri
    MENYIMPAN token ini sebagai cookie httpOnly, tapi itu terjadi di origin
    Next.js (lewat route handler /api/sesi), bukan di sini — jadi keberatan di
    atas tetap berlaku untuk komunikasi backend ini.
    """

    token: str
    kedaluwarsa: datetime
    username: str
    role: str


# ---------------------------------------------------------------------------
# Akun (peran admin saja) — manajemen pengguna/pengelola/admin lain
# ---------------------------------------------------------------------------


class AkunOut(BaseModel):
    """Tanpa password_hash: daftar akun ini bisa dilihat admin lain."""

    model_config = {"from_attributes": True}

    id: int
    username: str
    role: str
    aktif: bool
    dibuat_pada: datetime


class AkunBuatIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8)
    role: str


class AkunUbahIn(BaseModel):
    """Semua field opsional: PATCH hanya mengubah yang dikirim.

    `password` di sini adalah password BARU dalam bentuk teks biasa (bukan
    hash) — hash dilakukan di endpoint lewat hash_password(), sama seperti
    saat akun pertama kali dibuat.
    """

    role: str | None = None
    aktif: bool | None = None
    password: str | None = Field(default=None, min_length=8)


class BeritaMasukIn(BaseModel):
    """Form tambah berita manual (brief bagian 8).

    `klasifikasi_operasi` dan `bentuk` di sini adalah label ACUAN dari
    admin, bukan hasil akhir: teks tetap dikirim ke pipeline AI yang sama
    dengan crawler. Kalau keduanya berbeda, label admin yang dipakai untuk
    tampilan dan prediksi AI disimpan berdampingan sebagai bahan confusion
    matrix.

    `klasifikasi_operasi`: SATU dari enam nilai (darat/laut/udara/siber/
    lintas-matra/kebijakan-umum) — bukan `matra`, karena nilainya bisa
    berupa kategori tambahan yang BUKAN matra. Endpoint yang menerima field
    ini (routers/admin.py) memecahnya ke kolom matra/kategori_tambahan yang
    tepat lewat models.py::pisah_klasifikasi_operasi().
    """

    judul: str = Field(min_length=5)
    teks: str = Field(min_length=50, description="Teks berita yang dikirim ke AI")
    nama_media: str = Field(min_length=2)
    tier: str
    url: str | None = None
    tanggal_terbit: date | None = None
    negara_kode: str = Field(min_length=3, max_length=3)
    negara_terlibat: list[str] = []
    klasifikasi_operasi: str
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
    klasifikasi_operasi: str | None = None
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
