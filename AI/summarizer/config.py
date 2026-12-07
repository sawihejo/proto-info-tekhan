"""Konfigurasi terpusat: kredensial, pilihan model, dan path direktori."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Muat .env dari root folder AI/ (satu level di atas file ini)
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
INPUT_DIR = DATA_DIR / "input"
OUTPUT_DIR = DATA_DIR / "output"

# --- Penyedia model -------------------------------------------------------
# "ollama" = model open-weight yang dijalankan sendiri (default sejak Siklus 1
# revisi). "gemini" = penyedia lama, dipertahankan untuk membandingkan skor
# rubrik terhadap baseline. Lihat penyedia.py untuk alasan lengkapnya.
PENYEDIA = os.getenv("PENYEDIA", "ollama").strip().lower()

# Alamat server Ollama. INILAH satu-satunya yang perlu diubah saat sistem
# dipindah dari laptop pengembangan ke server instansi, modelnya sama, kodenya
# sama, cukup arahkan ke host lain (mis. http://10.0.0.5:11434).
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# Panjang context window. Default Ollama cuma 4096 token, tidak cukup untuk
# prompt Tahap 2 yang memuat seluruh teks artikel + keenam fakta. Naikkan bila
# sumber beritanya panjang; turunkan bila VRAM server sempit (context besar
# memakan VRAM untuk KV cache, bersaing dengan bobot model itu sendiri).
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))

# Context window khusus sintesis mingguan, TERPISAH dari yang di atas.
#
# Beda kebutuhannya mendasar: pipeline harian memuat SATU artikel per panggilan,
# sedangkan laporan mingguan memuat PULUHAN ringkasan sekaligus. Dengan 8192,
# 30 ringkasan (~33.800 karakter, ~9.600 token) melampaui jendela dan Ollama
# membalas 500, bukan memotong dengan rapi. Terukur nyata pada laporan pertama.
#
# 16384 masih jauh di bawah batas qwen3:8b (40960) dan hanya dibayar sekali
# seminggu, bukan tiap artikel. Turunkan kalau VRAM server sempit; batas
# karakter di crawler/laporan_mingguan.py akan ikut menyesuaikan sendiri.
OLLAMA_NUM_CTX_MINGGUAN = int(os.getenv("OLLAMA_NUM_CTX_MINGGUAN", "16384"))

# Mode "thinking" (Qwen3 dkk). SENGAJA dimatikan, diukur pada qwen3:4b,
# artikel Menhan, tugas klasifikasi:
#
#   think=True  -> 32.6 detik, 6.275 karakter penalaran dibuang
#   think=False ->  2.5 detik
#
# 13x lebih cepat dengan hasil klasifikasi yang identik (lintas-matra, 0.95).
# Masuk akal: penalaran bebas menolong untuk soal terbuka, sementara tugas di
# sini sudah dipandu skema ketat + prompt yang eksplisit. Nyalakan lagi hanya
# kalau terbukti menaikkan kualitas ringkasan, dan ukur, jangan diasumsikan.
OLLAMA_THINK = os.getenv("OLLAMA_THINK", "0").strip().lower() in ("1", "true", "ya")

# Pemilihan model mengikuti brief: tier murah untuk klasifikasi/filter, tier
# lebih kuat untuk ekstraksi fakta + penyusunan ringkasan inti. Pemisahan itu
# dipertahankan walau di Ollama keduanya sama-sama gratis, karena model kecil
# jauh lebih cepat untuk tugas filter yang dijalankan ke SEMUA artikel hasil
# crawl, sementara model besar hanya dipakai untuk artikel yang lolos filter.
_DEFAULT_MODEL: dict[str, tuple[str, str]] = {
    # penyedia: (klasifikasi, ringkasan)
    "ollama": ("qwen3:4b", "qwen3:8b"),
    "gemini": ("gemini-3.5-flash-lite", "gemini-3.6-flash"),
}
_klasifikasi_bawaan, _ringkasan_bawaan = _DEFAULT_MODEL.get(
    PENYEDIA, _DEFAULT_MODEL["ollama"]
)

MODEL_KLASIFIKASI = os.getenv("MODEL_KLASIFIKASI", _klasifikasi_bawaan)
MODEL_RINGKASAN = os.getenv("MODEL_RINGKASAN", _ringkasan_bawaan)

# Model untuk lampiran laporan mingguan format Nota Dinas (Fakta, Kelebihan/
# Kekurangan, Perbandingan, Benefit, Kesimpulan/Saran per topik unggulan).
# Default = MODEL_RINGKASAN: tugasnya sejenis (menulis dari bahan yang sudah
# diringkas, bukan membaca ulang teks mentah), jadi model yang sama cukup.
# Dipisah jadi env sendiri supaya bisa dinaikkan (mis. qwen3:14b) tanpa ikut
# menaikkan beban pipeline harian yang jalan per-artikel, bila di server
# deploy nanti VRAM-nya cukup dan kualitas lampiran perlu ditingkatkan.
MODEL_LAPORAN = os.getenv("MODEL_LAPORAN", MODEL_RINGKASAN)

# Temperature rendah untuk tugas faktual (klasifikasi & ekstraksi), sedikit
# lebih tinggi untuk penulisan ringkasan supaya bahasanya tidak kaku.
TEMPERATURE_FAKTUAL = 0.2
TEMPERATURE_RINGKASAN = 0.6


def get_api_key() -> str:
    """Ambil API key Gemini, dengan pesan error yang jelas kalau belum diisi.

    Hanya relevan saat PENYEDIA=gemini; Ollama tidak memakai API key.
    """
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY belum diset. Salin .env.example menjadi .env, lalu isi "
            "API key yang bisa diambil gratis di https://aistudio.google.com/apikey"
        )
    return key


def ensure_dirs() -> None:
    """Buat direktori data kalau belum ada."""
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
