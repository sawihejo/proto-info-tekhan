"""Pipeline two-stage: klasifikasi -> ekstraksi fakta -> ringkasan inti.

Tiap tahap dibuat sebagai fungsi terpisah supaya bisa dipanggil sendiri-sendiri
dari notebook saat menyetel prompt, tanpa harus menjalankan seluruh rantai.

Provider: Gemini API (google-genai) lewat Interactions API. Seluruh detail
pemanggilan API terkurung di fungsi `_minta_json` di bawah — kalau suatu saat
pindah provider lagi, hanya fungsi itu dan config.py yang perlu diubah.

Parameter `pelacak` (PelacakUsage) bersifat opsional di semua fungsi — kalau
tidak diisi, token usage tidak dicatat. Dipakai oleh evaluasi.py untuk
membangun data biaya riil per artikel.
"""

from __future__ import annotations

from datetime import datetime
from typing import TypeVar

from google import genai
from pydantic import BaseModel, ValidationError

from . import config, prompts
from .schema import Fakta, HasilAnalisis, HasilKlasifikasi, HasilRingkasan
from .usage import PelacakUsage

T = TypeVar("T", bound=BaseModel)


def buat_client() -> genai.Client:
    # Timeout eksplisit (ms) — tanpa ini, request yang macet di sisi jaringan/API
    # bisa menggantung tanpa batas waktu (pernah kejadian saat testing).
    return genai.Client(
        api_key=config.get_api_key(),
        http_options={"timeout": 120_000},
    )


def _minta_json(
    client: genai.Client,
    model: str,
    system_instruction: str,
    prompt: str,
    schema: type[T],
    temperature: float,
    pelacak: PelacakUsage | None = None,
    file_artikel: str = "",
    tahap: str = "",
) -> T:
    """Panggil model dan paksa outputnya sesuai `schema`.

    Satu-satunya titik di modul ini yang menyentuh SDK provider.
    """
    interaction = client.interactions.create(
        model=model,
        system_instruction=system_instruction,
        input=prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": schema.model_json_schema(),
        },
        generation_config={"temperature": temperature},
    )

    if pelacak is not None:
        pelacak.catat(file_artikel, tahap, model, interaction.usage)

    teks = interaction.output_text
    try:
        return schema.model_validate_json(teks)
    except ValidationError as exc:
        # Kalau ini terjadi, biasanya prompt atau schema-nya yang perlu diperbaiki,
        # jadi tampilkan output mentahnya supaya bisa langsung didiagnosis.
        raise RuntimeError(
            f"Output model tidak sesuai skema {schema.__name__}.\n"
            f"Output mentah:\n{teks[:1000]}"
        ) from exc


def klasifikasi(
    client: genai.Client,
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
    client: genai.Client,
    judul: str,
    teks: str,
    pelacak: PelacakUsage | None = None,
    file_artikel: str = "",
) -> Fakta:
    """Tahap 1 — ekstraksi fakta internal. Tidak ditampilkan ke user."""
    return _minta_json(
        client,
        model=config.MODEL_RINGKASAN,
        system_instruction=prompts.SYSTEM_EKSTRAKSI,
        prompt=prompts.TEMPLATE_EKSTRAKSI.format(judul=judul, teks=teks),
        schema=Fakta,
        temperature=config.TEMPERATURE_FAKTUAL,
        pelacak=pelacak,
        file_artikel=file_artikel,
        tahap="ekstraksi_fakta",
    )


def susun_ringkasan(
    client: genai.Client,
    judul: str,
    teks: str,
    fakta: Fakta,
    pelacak: PelacakUsage | None = None,
    file_artikel: str = "",
) -> HasilRingkasan:
    """Tahap 2 — ringkasan inti berdasarkan fakta tahap 1."""
    return _minta_json(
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
    )


def analisis(
    judul: str,
    teks: str,
    client: genai.Client | None = None,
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
        raise ValueError(
            f"Berita dinilai tidak relevan: {hasil_klasifikasi.alasan_singkat}"
        )

    fakta = ekstrak_fakta(client, judul, teks, pelacak=pelacak, file_artikel=file_artikel)
    ringkasan = susun_ringkasan(
        client, judul, teks, fakta, pelacak=pelacak, file_artikel=file_artikel
    )

    return HasilAnalisis(
        judul=judul,
        fakta=fakta,
        ringkasan_inti=ringkasan.ringkasan_inti,
        klasifikasi_matra=hasil_klasifikasi.matra,
        confidence_score=hasil_klasifikasi.confidence_score,
        entitas_alutsista=ringkasan.entitas_alutsista,
        relevan=hasil_klasifikasi.relevan,
        alasan_klasifikasi=hasil_klasifikasi.alasan_singkat,
        model_versi=f"{config.MODEL_KLASIFIKASI}+{config.MODEL_RINGKASAN}",
        dihasilkan_pada=datetime.now().isoformat(timespec="seconds"),
    )
