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

from pydantic import BaseModel, ConfigDict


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
    """Bentuk untuk daftar/peta — tanpa teks ringkasan penuh.

    Dipisah dari BeritaDetailOut supaya endpoint daftar tidak mengirim ratusan
    paragraf yang tidak ditampilkan di kartu daftar.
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

    asal_input: str
    entitas: list[str] = []


class BeritaDetailOut(BeritaRingkasOut):
    """Bentuk untuk halaman detail — menambah ringkasan penuh & jejak audit."""

    ringkasan: RingkasanOut | None = None
    alasan_klasifikasi: str | None = None

    # Jejak kata kunci yang memicu filter negara. Ditampilkan di halaman
    # "Tentang Data" sebagai transparansi kenapa berita ini masuk (brief
    # bagian 4) — untuk sistem OSINT, "kenapa ini ada" perlu bisa ditelusuri.
    catatan_filter: str | None = None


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
