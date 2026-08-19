"""Skema output AI.

Model-model di sini dipakai dua arah:
1. Sebagai schema structured output ke Gemini API (dijamin valid saat parsing).
2. Sebagai bentuk data yang nanti dipetakan ke tabel `ringkasan_berita`,
   `klasifikasi`, dan `entitas_alutsista` di fase backend.

Catatan teknis: `Matra` sengaja ditulis sebagai `Literal`, bukan `class Matra(Enum)`.
Pydantic menerjemahkan Enum menjadi referensi `$ref`/`$defs` di JSON Schema, dan
dukungan Gemini terhadap konstruksi itu tidak dijamin. `Literal` menghasilkan
daftar `enum` inline yang aman dikirim apa adanya.

Catatan produk: nilai "lintas-matra" ditambahkan setelah checkpoint evaluasi
5-artikel menemukan model memaksakan salah satu dari 4 matra bahkan untuk
berita yang secara genuin membahas latihan gabungan tiga matra, atau berita
kebijakan/industri pertahanan yang tidak spesifik ke satu domain (mis. RUU
kerja sama industri pertahanan AS-Israel). Tanpa jalan keluar ini, model
menebak berdasarkan asosiasi umum alih-alih bukti tekstual, lalu mengarang
alasan yang kedengarannya meyakinkan.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Matra = Literal["darat", "laut", "udara", "siber", "lintas-matra"]

MATRA_VALUES: tuple[str, ...] = ("darat", "laut", "udara", "siber", "lintas-matra")

# Tiga bentuk kerja sama militer yang masuk kriteria inklusi (brief bagian 2),
# ditambah dua nilai yang TIDAK ada di brief:
#
# - "pengembangan-domestik": berita pengembangan alutsista suatu negara yang
#   bukan hasil kerja sama bilateral. Sudah dipakai frontend sejak awal.
# - "lainnya": jaring pengaman untuk berita kebijakan/anggaran/industri yang
#   tidak jatuh ke bentuk mana pun. Ditambahkan mengikuti pelajaran dari
#   `Matra`: memaksa model memilih dari daftar yang tidak memuat jawaban benar
#   membuatnya menebak, lalu mengarang alasan yang terdengar meyakinkan.
#   Lebih baik model bilang "lainnya" daripada memaksakan label yang salah.
Bentuk = Literal[
    "latihan-bersama",
    "pengadaan-alutsista",
    "perjanjian-pertahanan",
    "pengembangan-domestik",
    "lainnya",
]

BENTUK_VALUES: tuple[str, ...] = (
    "latihan-bersama",
    "pengadaan-alutsista",
    "perjanjian-pertahanan",
    "pengembangan-domestik",
    "lainnya",
)


class Fakta(BaseModel):
    """Fakta dasar hasil tahap 1. Disimpan di backend, TIDAK ditampilkan
    literal ke user — dipakai untuk filtering, pencarian entitas, dan
    evaluasi rubrik akurasi."""

    what: str = Field(description="Peristiwa atau tindakan inti yang terjadi.")
    who: str = Field(description="Aktor yang terlibat: negara, institusi, perusahaan.")
    when: str = Field(description="Waktu peristiwa seperti disebut di sumber.")
    where: str = Field(description="Lokasi atau yurisdiksi peristiwa.")
    why: str = Field(description="Alasan atau latar belakang yang disebut sumber.")
    how: str = Field(description="Mekanisme atau cara peristiwa berlangsung.")


class HasilKlasifikasi(BaseModel):
    """Output tahap filter/klasifikasi (model tier murah)."""

    relevan: bool = Field(
        description="True bila berita menyebut entitas teknologi pertahanan konkret."
    )
    matra: Matra = Field(description="Matra dominan dalam berita.")
    bentuk: Bentuk = Field(
        description=(
            "Bentuk kerja sama militer yang dibahas berita. Pilih 'lainnya' "
            "bila berita tidak membahas kerja sama maupun pengembangan "
            "alutsista suatu negara."
        )
    )
    confidence_score: float = Field(
        description="Keyakinan klasifikasi matra, rentang 0.0 sampai 1.0."
    )
    alasan_singkat: str = Field(
        description="Satu kalimat alasan penetapan matra. Untuk audit, bukan untuk user."
    )


class HasilRingkasan(BaseModel):
    """Output tahap 2 (model tier kuat)."""

    ringkasan_inti: str = Field(
        description=(
            "1-2 paragraf naratif yang menjelaskan inti peristiwa dan "
            "signifikansinya dalam konteks pertahanan."
        )
    )
    entitas_alutsista: list[str] = Field(
        description=(
            "Nama sistem senjata atau platform yang disebut di teks sumber. "
            "Kosongkan bila tidak ada yang disebut eksplisit."
        )
    )


class HasilAnalisis(BaseModel):
    """Gabungan seluruh pipeline — inilah yang ditulis ke file JSON.

    Tidak pernah dikirim ke API; dirakit di sisi kita dari ketiga tahap.
    """

    judul: str
    fakta: Fakta
    ringkasan_inti: str
    klasifikasi_matra: Matra
    bentuk_kerja_sama: Bentuk
    confidence_score: float
    entitas_alutsista: list[str]
    relevan: bool
    alasan_klasifikasi: str
    model_versi: str
    dihasilkan_pada: str
