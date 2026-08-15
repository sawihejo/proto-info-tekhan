"""Lapisan penyedia (provider) model bahasa.

SELURUH kode yang menyentuh SDK/HTTP milik penyedia terkurung di berkas ini.
`pipeline.py` di atasnya hanya tahu satu hal: "kirim prompt, dapat JSON sesuai
skema". Konsekuensinya, berpindah penyedia — atau memindahkan model dari laptop
pengembangan ke server instansi nanti — cukup mengubah berkas ini dan `.env`,
tanpa menyentuh prompt, skema, pipeline, apalagi backend.

Itu bukan abstraksi spekulatif: proyek ini sudah dua kali berpindah penyedia
(Claude -> Gemini -> Ollama), dan rencananya berpindah host sekali lagi saat
diserahkan ke instansi.

Dua penyedia tersedia:

- `PenyediaOllama`  — default. Model open-weight yang dijalankan sendiri, jadi
  tidak ada kuota, tidak ada API key, dan teks berita tidak keluar dari mesin
  sendiri (pertimbangan yang relevan untuk sistem OSINT pertahanan).
  Pindah ke server instansi = ganti `OLLAMA_HOST` di `.env`.
- `PenyediaGemini`  — dipertahankan sebagai pembanding. Baseline skor rubrik
  yang sudah ada dihasilkan olehnya (lihat data/eval/hasil_evaluasi_baseline_gemini.csv),
  jadi kemampuan menjalankannya ulang masih diperlukan untuk perbandingan
  yang adil, bukan sekadar peninggalan.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import httpx


@dataclass
class Balasan:
    """Hasil satu panggilan model, sudah dinormalkan lintas penyedia.

    Nama field usage berbeda-beda tiap penyedia (Gemini: `total_input_tokens`,
    Ollama: `prompt_eval_count`). Penormalan dilakukan di sini supaya
    `usage.py` dan pencatatan biaya tidak perlu tahu penyedia mana yang aktif.
    """

    teks: str
    input_tokens: int
    output_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class Penyedia(Protocol):
    """Kontrak minimal yang harus dipenuhi sebuah penyedia."""

    nama: str

    def minta_json(
        self,
        *,
        model: str,
        system_instruction: str,
        prompt: str,
        skema_json: dict[str, Any],
        temperature: float,
    ) -> Balasan:
        """Minta model membalas JSON yang patuh pada `skema_json`."""
        ...


# --- Ollama ---------------------------------------------------------------


class PenyediaOllama:
    """Model open-weight lewat Ollama (lokal atau server sendiri).

    Memakai endpoint native `/api/chat` dengan parameter `format` diisi JSON
    Schema. Ollama menerjemahkannya menjadi constrained decoding lewat
    GBNF/XGrammar, artinya kepatuhan skema ditegakkan saat token digenerate —
    bukan sekadar diminta lewat prompt lalu diharapkan patuh. Ini penting
    karena model 8B jauh lebih sering melanggar instruksi format daripada
    model frontier.

    Catatan: endpoint OpenAI-compatible (`/v1/chat/completions`) juga ada di
    Ollama, tapi jalur native inilah yang dokumentasinya menjamin dukungan
    JSON Schema penuh, jadi itu yang dipakai.
    """

    nama = "ollama"

    def __init__(
        self,
        host: str,
        num_ctx: int = 8192,
        think: bool = False,
        timeout_detik: float = 300.0,
    ) -> None:
        # Timeout jauh lebih longgar daripada versi Gemini (120 detik). Inferensi
        # lokal di GPU laptop memang lebih lambat, dan sebagian layer bisa
        # ter-offload ke CPU kalau model tidak muat di VRAM — sekali generate
        # bisa menyentuh menit, bukan detik.
        self.host = host.rstrip("/")
        self.num_ctx = num_ctx
        self.think = think
        # Sebagian model tidak mengenal parameter `think` sama sekali dan
        # menolak request yang memuatnya. Kalau itu terjadi, dicatat di sini
        # supaya percobaan ulang cukup sekali, bukan tiap panggilan.
        self._think_ditolak = False
        self._klien = httpx.Client(timeout=timeout_detik)

    def minta_json(
        self,
        *,
        model: str,
        system_instruction: str,
        prompt: str,
        skema_json: dict[str, Any],
        temperature: float,
    ) -> Balasan:
        badan: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": prompt},
            ],
            "format": skema_json,
            "stream": False,
            "options": {
                "temperature": temperature,
                # Dinaikkan dari default Ollama (4096) sebagai margin aman.
                # Prompt Tahap 2 memuat judul + SELURUH teks artikel + keenam
                # fakta Tahap 1 sekaligus. Artikel uji terberat baru ~2.600
                # token, jadi 4096 sebetulnya masih muat — tapi tipis, dan
                # artikel hasil crawl bisa jauh lebih panjang. Yang membuat ini
                # penting: kelebihan panjang dipotong DIAM-DIAM tanpa error,
                # jadi kegagalannya tak terlihat sampai ada yang membandingkan
                # ringkasan dengan sumbernya.
                "num_ctx": self.num_ctx,
            },
        }
        if not self._think_ditolak:
            badan["think"] = self.think

        r = self._klien.post(f"{self.host}/api/chat", json=badan)

        # Model tanpa mode thinking menolak parameternya. Coba lagi tanpa itu.
        if r.status_code == 400 and "think" in r.text.lower():
            self._think_ditolak = True
            badan.pop("think", None)
            r = self._klien.post(f"{self.host}/api/chat", json=badan)

        if r.status_code == 404:
            # Pesan default Ollama ("model not found") mudah terlewat karena
            # terbungkus JSON error HTTP; dinaikkan jadi instruksi konkret.
            raise RuntimeError(
                f"Model '{model}' belum diunduh di Ollama ({self.host}).\n"
                f"Jalankan:  ollama pull {model}"
            )
        r.raise_for_status()
        data = r.json()

        return Balasan(
            teks=data["message"]["content"],
            input_tokens=data.get("prompt_eval_count", 0),
            output_tokens=data.get("eval_count", 0),
        )

    def daftar_model(self) -> list[str]:
        """Nama model yang sudah terunduh — dipakai untuk pesan error & diagnosa."""
        r = self._klien.get(f"{self.host}/api/tags")
        r.raise_for_status()
        return [m["name"] for m in r.json().get("models", [])]


# --- Gemini ---------------------------------------------------------------


class PenyediaGemini:
    """Gemini API lewat Interactions API (penyedia lama, untuk pembanding)."""

    nama = "gemini"

    def __init__(self, api_key: str, timeout_ms: int = 120_000) -> None:
        # Import ditaruh di dalam __init__, bukan di puncak modul, supaya
        # `google-genai` tidak wajib terpasang hanya untuk memakai Ollama.
        from google import genai

        self._klien = genai.Client(
            api_key=api_key,
            http_options={"timeout": timeout_ms},
        )

    def minta_json(
        self,
        *,
        model: str,
        system_instruction: str,
        prompt: str,
        skema_json: dict[str, Any],
        temperature: float,
    ) -> Balasan:
        interaction = self._klien.interactions.create(
            model=model,
            system_instruction=system_instruction,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": skema_json,
            },
            generation_config={"temperature": temperature},
        )
        usage = interaction.usage
        return Balasan(
            teks=interaction.output_text,
            input_tokens=getattr(usage, "total_input_tokens", 0),
            output_tokens=getattr(usage, "total_output_tokens", 0),
        )


# --- Pabrik ---------------------------------------------------------------


def buat_penyedia(nama: str, **kwargs: Any) -> Penyedia:
    """Bangun penyedia berdasarkan namanya (lihat config.PENYEDIA)."""
    if nama == "ollama":
        return PenyediaOllama(
            host=kwargs["host"],
            num_ctx=kwargs.get("num_ctx", 8192),
            think=kwargs.get("think", False),
        )
    if nama == "gemini":
        return PenyediaGemini(api_key=kwargs["api_key"])
    raise ValueError(
        f"Penyedia '{nama}' tidak dikenal. Pilihan yang ada: ollama, gemini. "
        "Set lewat PENYEDIA di AI/.env"
    )


__all__ = [
    "Balasan",
    "Penyedia",
    "PenyediaGemini",
    "PenyediaOllama",
    "buat_penyedia",
]
