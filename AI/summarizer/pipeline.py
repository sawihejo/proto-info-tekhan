"""Pipeline two-stage: klasifikasi -> ekstraksi fakta -> ringkasan inti.

Tiap tahap dibuat sebagai fungsi terpisah supaya bisa dipanggil sendiri-sendiri
dari notebook saat menyetel prompt, tanpa harus menjalankan seluruh rantai.

Modul ini TIDAK tahu penyedia mana yang dipakai. Seluruh detail SDK/HTTP ada
di penyedia.py; di sini yang ada hanya urutan tahap, prompt, dan skema. Itu
yang membuat perpindahan penyedia (dan nanti perpindahan ke server instansi)
tidak menyentuh logika bisnis.

Parameter `pelacak` (PelacakUsage) bersifat opsional di semua fungsi — kalau
tidak diisi, token usage tidak dicatat. Dipakai oleh evaluasi.py untuk
membangun data biaya riil per artikel.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from datetime import datetime
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from . import config, prompts, validasi
from .penyedia import Penyedia, buat_penyedia
from .schema import Fakta, HasilAnalisis, HasilKlasifikasi, HasilRingkasan
from .usage import PelacakUsage

T = TypeVar("T", bound=BaseModel)

# Berapa kali satu tahap diulang bila outputnya gagal pemeriksaan kewarasan.
# 2 percobaan tambahan sudah cukup: kegagalan yang teramati bersifat acak dan
# tidak berulang pada percobaan berikutnya (lihat validasi.py). Kalau tiga-
# tiganya gagal, kemungkinan besar masalahnya bukan keberuntungan sampling —
# lebih baik melempar error daripada menyimpan hasil yang meragukan.
PERCOBAAN_MAKS = 3


def buat_client() -> Penyedia:
    """Bangun penyedia sesuai config.PENYEDIA.

    Namanya dipertahankan ("client", bukan "penyedia") karena sudah dipanggil
    dari evaluasi.py, backend/crawler/pipeline_harian.py, dan notebook —
    mengganti nama hanya menambah kerja tanpa manfaat.
    """
    if config.PENYEDIA == "gemini":
        return buat_penyedia("gemini", api_key=config.get_api_key())
    return buat_penyedia(
        config.PENYEDIA,
        host=config.OLLAMA_HOST,
        num_ctx=config.OLLAMA_NUM_CTX,
        think=config.OLLAMA_THINK,
    )


def _minta_json(
    client: Penyedia,
    model: str,
    system_instruction: str,
    prompt: str,
    schema: type[T],
    temperature: float,
    pelacak: PelacakUsage | None = None,
    file_artikel: str = "",
    tahap: str = "",
) -> T:
    """Panggil model dan paksa outputnya sesuai `schema`."""
    balasan = client.minta_json(
        model=model,
        system_instruction=system_instruction,
        prompt=prompt,
        skema_json=schema.model_json_schema(),
        temperature=temperature,
    )

    if pelacak is not None:
        pelacak.catat(file_artikel, tahap, model, balasan)

    teks = balasan.teks
    try:
        return schema.model_validate_json(teks)
    except ValidationError as exc:
        # Kalau ini terjadi, biasanya prompt atau schema-nya yang perlu diperbaiki,
        # jadi tampilkan output mentahnya supaya bisa langsung didiagnosis.
        raise RuntimeError(
            f"Output model tidak sesuai skema {schema.__name__} "
            f"(penyedia={client.nama}, model={model}).\n"
            f"Output mentah:\n{teks[:1000]}"
        ) from exc


def _ulang_sampai_wajar(
    panggil: Callable[[], T],
    periksa: Callable[[T], str | None],
    tahap: str,
    judul: str,
) -> T:
    """Jalankan `panggil`, ulangi bila `periksa` menolak hasilnya.

    Percobaan ulang polos (tanpa mengubah prompt) memang yang tepat di sini:
    kegagalannya berasal dari keacakan sampling, bukan dari prompt yang salah —
    artikel yang sama menghasilkan output wajar saat diulang. Mengubah prompt
    di tengah jalan justru akan membuat hasil antar-artikel tidak sebanding.

    Peringatan sengaja ditulis ke stderr, bukan ditelan diam-diam: frekuensi
    kegagalan adalah data yang perlu diketahui saat menilai kelayakan model.
    """
    alasan_terakhir = ""
    for percobaan in range(1, PERCOBAAN_MAKS + 1):
        hasil = panggil()
        alasan = periksa(hasil)
        if alasan is None:
            if percobaan > 1:
                print(
                    f"  [validasi] '{judul[:45]}' tahap {tahap}: "
                    f"lolos pada percobaan ke-{percobaan}.",
                    file=sys.stderr,
                )
            return hasil
        alasan_terakhir = alasan
        print(
            f"  [validasi] '{judul[:45]}' tahap {tahap} percobaan {percobaan}"
            f"/{PERCOBAAN_MAKS} ditolak: {alasan}",
            file=sys.stderr,
        )

    raise RuntimeError(
        f"Tahap {tahap} gagal pemeriksaan kewarasan {PERCOBAAN_MAKS} kali "
        f"berturut-turut untuk '{judul[:60]}'. Alasan terakhir: {alasan_terakhir}"
    )


def klasifikasi(
    client: Penyedia,
    judul: str,
    teks: str,
    pelacak: PelacakUsage | None = None,
    file_artikel: str = "",
) -> HasilKlasifikasi:
    """Tahap 0 — filter relevansi + klasifikasi matra (model tier murah)."""
    return _minta_json(
        client,
        model=config.MODEL_KLASIFIKASI,
        system_instruction=prompts.SYSTEM_KLASIFIKASI,
        prompt=prompts.TEMPLATE_KLASIFIKASI.format(judul=judul, teks=teks),
        schema=HasilKlasifikasi,
        temperature=config.TEMPERATURE_FAKTUAL,
        pelacak=pelacak,
        file_artikel=file_artikel,
        tahap="klasifikasi",
    )


def ekstrak_fakta(
    client: Penyedia,
    judul: str,
    teks: str,
    pelacak: PelacakUsage | None = None,
    file_artikel: str = "",
) -> Fakta:
    """Tahap 1 — ekstraksi fakta internal. Tidak ditampilkan ke user."""
    return _ulang_sampai_wajar(
        lambda: _minta_json(
            client,
            model=config.MODEL_RINGKASAN,
            system_instruction=prompts.SYSTEM_EKSTRAKSI,
            prompt=prompts.TEMPLATE_EKSTRAKSI.format(judul=judul, teks=teks),
            schema=Fakta,
            temperature=config.TEMPERATURE_FAKTUAL,
            pelacak=pelacak,
            file_artikel=file_artikel,
            tahap="ekstraksi_fakta",
        ),
        periksa=validasi.periksa_fakta,
        tahap="ekstraksi fakta",
        judul=judul,
    )


def susun_ringkasan(
    client: Penyedia,
    judul: str,
    teks: str,
    fakta: Fakta,
    pelacak: PelacakUsage | None = None,
    file_artikel: str = "",
) -> HasilRingkasan:
    """Tahap 2 — ringkasan inti berdasarkan fakta tahap 1."""
    return _ulang_sampai_wajar(
        lambda: _minta_json(
            client,
            model=config.MODEL_RINGKASAN,
            system_instruction=prompts.SYSTEM_RINGKASAN,
            prompt=prompts.TEMPLATE_RINGKASAN.format(
                judul=judul,
                teks=teks,
                what=fakta.what,
                who=fakta.who,
                when=fakta.when,
                where=fakta.where,
                why=fakta.why,
                how=fakta.how,
            ),
            schema=HasilRingkasan,
            temperature=config.TEMPERATURE_RINGKASAN,
            pelacak=pelacak,
            file_artikel=file_artikel,
            tahap="ringkasan",
        ),
        periksa=lambda h: validasi.periksa_ringkasan(h, judul, teks),
        tahap="ringkasan",
        judul=judul,
    )


class BeritaTidakRelevan(Exception):
    """Berita ditolak filter relevansi, dan pemanggil minta berhenti di situ.

    Kelas sendiri, bukan ValueError, karena dua alasan yang keduanya nyata:

    1. Ini BUKAN kegagalan. Crawler menandai berita 'gagal' berdasarkan
       exception, dan berita tidak relevan yang tertandai gagal akan terlihat
       seolah pipeline-nya rusak — padahal filternya justru bekerja.
    2. Hasil klasifikasinya ikut dibawa. Tanpa itu pemanggil harus menjalankan
       ulang tahap klasifikasi hanya untuk tahu alasan penolakannya, dan
       alasan itulah yang membuat keputusan filter bisa diaudit (brief bagian 4:
       "kenapa ini TIDAK ada" sama pentingnya dengan "kenapa ini ada").
    """

    def __init__(self, klasifikasi: HasilKlasifikasi) -> None:
        super().__init__(f"Berita dinilai tidak relevan: {klasifikasi.alasan_singkat}")
        self.klasifikasi = klasifikasi


def analisis(
    judul: str,
    teks: str,
    client: Penyedia | None = None,
    lanjut_meski_tidak_relevan: bool = True,
    pelacak: PelacakUsage | None = None,
    file_artikel: str = "",
) -> HasilAnalisis:
    """Jalankan seluruh rantai untuk satu artikel.

    `lanjut_meski_tidak_relevan` sengaja default True di tahap prototipe: saat
    menyetel prompt kamu tetap ingin melihat ringkasannya walau filter menolak,
    supaya bisa menilai apakah filternya yang salah. Set False nanti saat
    pipeline dipasang ke crawler.
    """
    client = client or buat_client()

    hasil_klasifikasi = klasifikasi(
        client, judul, teks, pelacak=pelacak, file_artikel=file_artikel
    )
    if not hasil_klasifikasi.relevan and not lanjut_meski_tidak_relevan:
        raise BeritaTidakRelevan(hasil_klasifikasi)

    fakta = ekstrak_fakta(client, judul, teks, pelacak=pelacak, file_artikel=file_artikel)
    ringkasan = susun_ringkasan(
        client, judul, teks, fakta, pelacak=pelacak, file_artikel=file_artikel
    )

    return HasilAnalisis(
        judul=judul,
        fakta=fakta,
        ringkasan_inti=ringkasan.ringkasan_inti,
        klasifikasi_operasi=hasil_klasifikasi.klasifikasi_operasi,
        bentuk_kerja_sama=hasil_klasifikasi.bentuk,
        confidence_score=hasil_klasifikasi.confidence_score,
        entitas_alutsista=ringkasan.entitas_alutsista,
        relevan=hasil_klasifikasi.relevan,
        alasan_klasifikasi=hasil_klasifikasi.alasan_singkat,
        # Penyedia ikut dicatat, bukan hanya nama model: skor rubrik dari
        # Ollama dan Gemini akan dibandingkan berdampingan, dan nama model
        # saja tidak cukup menjelaskan dari mana suatu hasil berasal.
        model_versi=(
            f"{client.nama}:{config.MODEL_KLASIFIKASI}+{config.MODEL_RINGKASAN}"
        ),
        dihasilkan_pada=datetime.now().isoformat(timespec="seconds"),
    )
