# AI Summarizer — Berita Teknologi Pertahanan

Modul Iterasi 1 (Proof of Concept): menerima teks 1 artikel berita pertahanan,
menghasilkan JSON berisi fakta internal + `ringkasan_inti` + klasifikasi matra.

Belum ada database, backend, atau frontend di tahap ini — fokusnya validasi
kualitas output AI.

## Setup

```powershell
cd e:\proto_info_tekhan\AI
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env    # lalu isi GEMINI_API_KEY di .env
```

API key diambil gratis di <https://aistudio.google.com/apikey>.

## Menjalankan

```powershell
python run.py data/input/contoh-berita.txt
```

Hasil tersimpan di `data/output/contoh-berita.json`.

Untuk menyetel prompt, buka `notebooks/01_eksplorasi_prompt.ipynb` di VSCode —
di sana tiap tahap bisa dijalankan terpisah supaya terlihat output antaranya.

## Checkpoint evaluasi (batch)

```powershell
python evaluasi.py
```

Memproses semua `.txt` asli di `data/input/` (kecuali contoh fiktif berprefix
`contoh-`), simpan JSON per artikel, catat token usage ke `data/eval/usage_log.csv`,
dan siapkan/perbarui `data/eval/hasil_evaluasi.csv` untuk diisi manual sesuai
`data/eval/rubrik.md`. Kolom metadata (url_asli, dst.) dipertahankan lintas run;
kolom skor selalu dikosongkan ulang karena skor lama tidak relevan untuk output
prompt yang baru.

## Struktur

| Path | Isi |
|---|---|
| `summarizer/config.py` | API key, pilihan model, path direktori |
| `summarizer/schema.py` | Skema output (Pydantic) — bentuknya mengikuti tabel DB nanti |
| `summarizer/prompts.py` | **Semua teks prompt.** File yang paling sering diubah |
| `summarizer/pipeline.py` | Pemanggilan Gemini API per tahap |
| `run.py` | CLI untuk memproses satu file artikel |
| `notebooks/` | Eksplorasi & penyetelan prompt |
| `data/input/` | Artikel uji (.txt: baris 1 = judul, sisanya = isi) |
| `data/output/` | Hasil JSON (tidak ikut ter-commit) |

## Alur pipeline

```
teks artikel
   ├─ Tahap 0  flash-lite → relevan? + matra + confidence
   ├─ Tahap 1  flash      → fakta (what/who/when/where/why/how)  [internal]
   └─ Tahap 2  flash      → ringkasan_inti + entitas_alutsista   [ke user]
```

Tahap 1 bukan untuk ditampilkan — fungsinya sebagai langkah verifikasi supaya
fakta kunci tidak terlewat saat Tahap 2 menulis, dan sebagai dasar evaluasi
rubrik akurasi.

## Pilihan model

Provider: **Gemini API** (`google-genai`), dipilih karena tersedia free tier —
brief awal menyebut Claude API, tetapi strukturnya sama: tier murah untuk
klasifikasi, tier kuat untuk ringkasan.

| Tahap | Model | Alasan |
|---|---|---|
| Klasifikasi matra & filter | `gemini-3.5-flash-lite` | Volume tinggi, tugas sederhana |
| Ekstraksi fakta + ringkasan | `gemini-3.6-flash` | Butuh pemahaman konteks & kualitas tulisan |

Keduanya masuk free tier. Bisa di-override lewat `.env` tanpa mengubah kode.

**Batas free tier terkonfirmasi lewat dashboard resmi** (ai.dev/rate-limit,
dicek 12 Agustus 2026 — bukan estimasi/tebakan dari error message lagi):

| Model | RPM (per menit) | RPD (per hari) | TPM |
|---|---|---|---|
| `gemini-3.5-flash` / `gemini-3.6-flash` (tier kuat) | 5 | **20** | 250K |
| `gemini-3.5-flash-lite` / `gemini-3.1-flash-lite` | 15 | **500** | 250K |

Tier kuat (dipakai `MODEL_RINGKASAN`) **25x lebih ketat** RPD-nya dan **3x**
lebih ketat RPM-nya dibanding tier lite (dipakai `MODEL_KLASIFIKASI`). Dua
request/artikel (ekstraksi + ringkasan) di tier kuat → **~10 artikel/hari**
maksimum. RPM 5 juga berarti pemrosesan tidak boleh terlalu cepat beruntun
walau RPD masih tersisa. Angka ini dikonfirmasi setelah dashboard
menunjukkan peak usage 21/20 dan 24/20 (RPD terlewati dua hari berturut-turut,
11-12 Agustus 2026). Relevan untuk proposal pendanaan: dengan target update
harian dan jumlah sumber berita lebih dari 10/hari, tier gratis tidak cukup
begitu Iterasi 2 (crawler otomatis) berjalan penuh — kecuali tahap ringkasan
juga diturunkan ke varian lite (trade-off kualitas vs kuota, lihat diskusi
di CATATAN-ITERASI-2.md).

**`gemini-2.5-flash` BUKAN pengganti yang kompatibel** untuk model tier kuat:
model ini tidak mendukung `response_format` terstruktur lewat Interactions
API — baris ini mengembalikan teks bebas berformat markdown, bukan JSON,
sehingga `schema.model_validate_json()` gagal total. Kalau kuota
`3.x-flash` habis, jangan asumsikan model Gemini lain otomatis bisa
menggantikan tanpa verifikasi — hanya keluarga `3.x-flash` yang sudah
terverifikasi mendukung structured output di pipeline ini.

Catatan teknis: SDK memakai **Interactions API** (`client.interactions.create`),
bukan `generate_content` seperti pada tutorial Gemini yang lebih lama.

## Kalau nanti pindah provider lagi

Batas ke provider sengaja dibuat sempit. Yang perlu diubah hanya:

- `summarizer/config.py` — nama env var + ID model
- `summarizer/pipeline.py` — fungsi `_minta_json` (satu-satunya yang menyentuh SDK)

`prompts.py` dan `schema.py` tidak tersentuh, jadi hasil penyetelan prompt dan
struktur data tidak hilang saat berganti provider.

## Catatan

- `data/input/contoh-berita.txt` adalah **data uji fiktif**, hanya untuk memastikan
  pipeline berjalan. Ganti dengan artikel asli sebelum evaluasi kualitas.
- Setiap artikel asli sebaiknya dicatat `url_asli`, `nama_media`, dan
  `tanggal_akses`-nya sejak sekarang — akan dibutuhkan di Iterasi 2 dan untuk
  halaman "Tentang Data".
