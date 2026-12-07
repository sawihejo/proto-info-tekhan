"""Skema output AI.

Model-model di sini dipakai dua arah:
1. Sebagai schema structured output ke Gemini API (dijamin valid saat parsing).
2. Sebagai bentuk data yang nanti dipetakan ke tabel `ringkasan_berita`,
   `klasifikasi`, dan `entitas_alutsista` di fase backend.

Catatan teknis: `KlasifikasiOperasi` sengaja ditulis sebagai `Literal`, bukan
`class KlasifikasiOperasi(Enum)`. Pydantic menerjemahkan Enum menjadi referensi
`$ref`/`$defs` di JSON Schema, dan dukungan Gemini terhadap konstruksi itu tidak
dijamin. `Literal` menghasilkan daftar `enum` inline yang aman dikirim apa
adanya.

Catatan produk: nilai "lintas-matra" ditambahkan setelah checkpoint evaluasi
5-artikel menemukan model memaksakan salah satu dari 4 matra bahkan untuk
berita yang secara genuin membahas latihan gabungan tiga matra, atau berita
kebijakan/industri pertahanan yang tidak spesifik ke satu domain (mis. RUU
kerja sama industri pertahanan AS-Israel). Tanpa jalan keluar ini, model
menebak berdasarkan asosiasi umum alih-alih bukti tekstual, lalu mengarang
alasan yang kedengarannya meyakinkan.

Catatan produk lanjutan: dulu field ini disebut `matra` dan lima nilainya
(darat/laut/udara/siber/lintas-matra) dianggap sejajar. Doktrin TNI hanya
mengenal tiga matra (darat/laut/udara) -- "siber" dan "lintas-matra" bukan
matra, sehingga field dan tipe ini di-rename jadi `klasifikasi_operasi`
supaya namanya sendiri tidak lagi menyiratkan keenam nilai itu setara.
Backend (`backend/app/models.py::pisah_klasifikasi_operasi`) yang memutuskan
kolom database mana (matra ATAU kategori_tambahan) yang menyimpan nilainya --
AI di sini tetap membuat SATU keputusan dari enam kemungkinan, bukan dua
keputusan terpisah. Nilai "kebijakan-umum" baru: dulu tercampur ke
"lintas-matra" (kriteria lama memuat dua arti sekaligus, lihat prompts.py),
dipisah supaya "lintas-matra" khusus operasi/latihan gabungan SUNGGUH
melibatkan >=2 angkatan.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

KlasifikasiOperasi = Literal[
    "darat", "laut", "udara", "siber", "lintas-matra", "kebijakan-umum"
]

KLASIFIKASI_OPERASI_VALUES: tuple[str, ...] = (
    "darat",
    "laut",
    "udara",
    "siber",
    "lintas-matra",
    "kebijakan-umum",
)

# Tiga bentuk kerja sama militer yang masuk kriteria inklusi (brief bagian 2),
# ditambah dua nilai yang TIDAK ada di brief:
#
# - "pengembangan-domestik": berita pengembangan alutsista suatu negara yang
#   bukan hasil kerja sama bilateral. Sudah dipakai frontend sejak awal.
# - "lainnya": jaring pengaman untuk berita kebijakan/anggaran/industri yang
#   tidak jatuh ke bentuk mana pun. Ditambahkan mengikuti pelajaran dari
#   `KlasifikasiOperasi`: memaksa model memilih dari daftar yang tidak memuat
#   jawaban benar membuatnya menebak, lalu mengarang alasan yang meyakinkan.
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


_POLA_EM_DASH = re.compile(r"\s*—\s*")


def _ganti_em_dash(teks: str) -> str:
    """Jaring pengaman: prompt sudah melarang em dash (—), tapi model bahasa
    tidak selalu patuh 100% (persis alasan `confidence_score` dinormalkan di
    bawah). Diganti koma, bukan dihapus, supaya kalimatnya tetap terbaca.

    Spasi di sekitar tanda dilucuti dulu (regex, bukan .replace() polos) —
    kalau tidak, "A — B" jadi "A , B" (koma kelebihan spasi di depan).
    """
    return _POLA_EM_DASH.sub(", ", teks)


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
    klasifikasi_operasi: KlasifikasiOperasi = Field(
        description=(
            "Matra (darat/laut/udara) bila jelas satu angkatan, ATAU kategori "
            "tambahan non-matra (siber/lintas-matra/kebijakan-umum) bila tidak."
        )
    )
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

    @field_validator("confidence_score")
    @classmethod
    def _confidence_ke_pecahan(cls, v: float) -> float:
        """Normalisasi ke 0.0-1.0, bukan sekadar validasi.

        Ditemukan lewat kegagalan nyata: qwen3:4b (model klasifikasi) sesekali
        mengembalikan skala 0-100 (mis. 90) walau prompt dan deskripsi field
        ini eksplisit meminta 0.0-1.0. Kolom `klasifikasi.confidence_score` di
        database dibatasi CHECK 0.0-1.0, jadi nilai yang lolos ke sana
        membatalkan seluruh baris — pada batch AI kedua Siklus 5, satu
        kejadian ini menghentikan 24 artikel yang belum sempat diproses.
        Ditebak sebagai persen kalau >1.0, lalu tetap dijepit ke [0,1] sebagai
        jaring pengaman untuk kasus yang bahkan bukan skala persen.
        """
        if v > 1.0:
            v = v / 100
        return max(0.0, min(1.0, v))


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


class HasilLaporanMingguan(BaseModel):
    """Output sintesis mingguan (panel monitoring, di atas fitur harian).

    Dibangun dari `ringkasan_inti` yang SUDAH ADA per artikel dalam satu
    minggu — bukan dari teks mentah artikel. Model hanya diminta menyimpulkan
    dan menyarankan, bukan meringkas ulang dari nol, jadi satu panggilan ini
    menggantikan pembacaan puluhan artikel penuh.
    """

    ringkasan: str = Field(
        description=(
            "1-2 paragraf simpulan tren minggu ini: pola yang menonjol antar "
            "berita, bukan pengulangan satu-satu tiap judul."
        )
    )
    saran: list[str] = Field(
        description=(
            "Poin-poin saran singkat untuk pemantauan minggu berikutnya, "
            "berdasarkan pola yang teramati. Kosongkan bila data terlalu "
            "sedikit untuk menyimpulkan pola apa pun."
        )
    )

    @field_validator("ringkasan")
    @classmethod
    def _tanpa_em_dash_ringkasan(cls, v: str) -> str:
        return _ganti_em_dash(v)

    @field_validator("saran")
    @classmethod
    def _tanpa_em_dash_saran(cls, v: list[str]) -> list[str]:
        return [_ganti_em_dash(s) for s in v]


class HasilAnalisis(BaseModel):
    """Gabungan seluruh pipeline — inilah yang ditulis ke file JSON.

    Tidak pernah dikirim ke API; dirakit di sisi kita dari ketiga tahap.
    """

    judul: str
    fakta: Fakta
    ringkasan_inti: str
    klasifikasi_operasi: KlasifikasiOperasi
    bentuk_kerja_sama: Bentuk
    confidence_score: float
    entitas_alutsista: list[str]
    relevan: bool
    alasan_klasifikasi: str
    model_versi: str
    dihasilkan_pada: str


def _tanpa_em_dash_list(v: list[str]) -> list[str]:
    return [_ganti_em_dash(s.strip()) for s in v]


class HasilFaktaTopik(BaseModel):
    """Output tahap Fakta lampiran mingguan (bagian B/C/D.1 Nota Dinas), untuk
    SATU topik unggulan (satu matra, satu alutsista/isu paling menonjol).

    Bahannya `ringkasan_inti` artikel-artikel topik ini yang SUDAH ADA, sama
    seperti HasilLaporanMingguan -- bukan teks mentah. Tiap butir diharapkan
    berdiri sendiri sebagai satu fakta terverifikasi dari sumber terbuka.
    """

    fakta: list[str] = Field(
        description=(
            "3-5 butir fakta, masing-masing satu-dua kalimat, diambil dari "
            "ringkasan artikel topik ini. Tiap butir diawali penyebutan "
            "sumbernya, mis. 'Dari sumber terbuka <nama media>, ...'."
        )
    )

    @field_validator("fakta")
    @classmethod
    def _bersih_fakta(cls, v: list[str]) -> list[str]:
        return _tanpa_em_dash_list(v)


class HasilKelebihanKekurangan(BaseModel):
    """Output tahap Analisis a/b lampiran mingguan: Kelebihan dan
    Kekurangan/Keterbatasan untuk satu topik unggulan."""

    kelebihan: list[str] = Field(
        description="3-5 butir keunggulan topik ini, satu-dua kalimat per butir."
    )
    kekurangan: list[str] = Field(
        description=(
            "3-5 butir kekurangan/keterbatasan topik ini, satu-dua kalimat "
            "per butir."
        )
    )

    @field_validator("kelebihan", "kekurangan")
    @classmethod
    def _bersih(cls, v: list[str]) -> list[str]:
        return _tanpa_em_dash_list(v)


class HasilPerbandinganBenefit(BaseModel):
    """Output tahap Analisis c/d lampiran mingguan: Perbandingan dengan
    alutsista yang dimiliki Indonesia, dan Benefit/Keunggulan apabila
    dimiliki Indonesia.

    Bahan pembandingnya adalah `referensi_teks` yang DIBANGUN BACKEND
    (backend/crawler/laporan_mingguan.py::cari_referensi_indonesia(), yang
    mencari berita Indonesia relevan dari database yang sudah kita
    kumpulkan sendiri, opsional ditambah AI/data/alutsista_indonesia.json
    bila diisi tim), BUKAN pengetahuan bawaan model -- model tidak bisa
    diandalkan hafal inventaris TNI. Kalau data referensi tidak memuat
    padanan, prompt mewajibkan model menulis "belum terdapat informasi
    terbuka", bukan mengarang.
    """

    perbandingan: list[str] = Field(
        description=(
            "1-3 butir perbandingan dengan alutsista yang dimiliki Indonesia "
            "berdasarkan data referensi yang diberikan. Bila tidak ada "
            "padanan di data referensi, tulis satu butir yang menyatakan "
            "belum ada informasi terbuka, jangan mengarang."
        )
    )
    benefit: list[str] = Field(
        description=(
            "2-5 butir manfaat/keunggulan strategis apabila kemampuan ini "
            "dimiliki Indonesia."
        )
    )

    @field_validator("perbandingan", "benefit")
    @classmethod
    def _bersih(cls, v: list[str]) -> list[str]:
        return _tanpa_em_dash_list(v)


class HasilKesimpulanSaranTopik(BaseModel):
    """Output tahap akhir lampiran mingguan untuk satu topik: satu paragraf
    Kesimpulan (bagian E) dan satu butir Saran (bagian F)."""

    kesimpulan: str = Field(
        description="Satu paragraf simpulan atas topik ini bagi kepentingan pertahanan nasional."
    )
    saran: str = Field(
        description="Satu butir saran tindak lanjut terkait topik ini."
    )

    @field_validator("kesimpulan", "saran")
    @classmethod
    def _bersih(cls, v: str) -> str:
        return _ganti_em_dash(v.strip())


class HasilReklasifikasiLintasMatra(BaseModel):
    """Output tahap reklasifikasi satu kali atas baris lama berkategori
    "lintas-matra" (backend/crawler/reklasifikasi_lintas_matra.py).

    Dulu "lintas-matra" memuat dua arti sekaligus: operasi/latihan gabungan
    SUNGGUH lintas angkatan, ATAU berita kebijakan/anggaran/industri umum
    tanpa domain spesifik. Tugas ini murni memilah baris LAMA ke salah satu
    dari dua arti itu, dibaca dari `alasan_klasifikasi` yang sudah tersimpan
    (bukan teks berita utuh) — jauh lebih murah daripada klasifikasi ulang
    penuh.
    """

    kategori: Literal["lintas-matra", "kebijakan-umum"] = Field(
        description=(
            "'lintas-matra' HANYA bila alasan menyebut eksplisit >=2 angkatan "
            "terlibat bersamaan (mis. latihan gabungan tiga matra). "
            "'kebijakan-umum' untuk selain itu (kebijakan/anggaran/perjanjian/"
            "industri pertahanan tanpa domain operasional spesifik)."
        )
    )
    alasan: str = Field(description="Satu kalimat alasan keputusan ini, untuk audit.")
