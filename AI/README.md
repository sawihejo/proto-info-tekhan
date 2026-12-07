# AI Summarizer — Berita Teknologi Pertahanan

Modul AI berdiri sendiri (bisa dijalankan tanpa database/backend/frontend):
menerima teks satu artikel berita pertahanan, menghasilkan JSON berisi fakta
internal + `ringkasan_inti` + klasifikasi matra. Dipanggil sebagai modul
Python langsung oleh `backend/crawler/pipeline_harian.py` (untuk tiap
artikel) dan `backend/crawler/laporan_mingguan.py` (untuk sintesis mingguan
per matra) — lihat "Titik integrasi" di `backend/README.md`.

## Setup

```powershell
cd e:\proto_info_tekhan\AI
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Penyedia default adalah **Ollama**, jadi tidak ada API key yang perlu diisi.
Yang dibutuhkan cuma server Ollama hidup dan modelnya sudah diunduh:

```powershell
ollama serve                  # biasanya sudah otomatis jalan setelah instalasi
ollama pull qwen3:4b          # model klasifikasi
ollama pull qwen3:8b          # model ringkasan
```

Kalau ruang drive sistem terbatas, arahkan penyimpanan model ke drive lain
**sebelum** `ollama pull` (model berukuran GB-an):

```powershell
[Environment]::SetEnvironmentVariable("OLLAMA_MODELS", "E:\ollama-models", "User")
```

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

> **Perhatian:** karena kolom skor selalu dikosongkan, salin dulu lembar skor
> yang sudah diisi sebelum menjalankan ulang. Skor era Gemini sudah diamankan
> di `data/eval/hasil_evaluasi_baseline_gemini.csv` sebagai pembanding.

## Struktur

| Path | Isi |
|---|---|
| `summarizer/config.py` | Pilihan penyedia & model, host, path direktori |
| `summarizer/penyedia.py` | **Satu-satunya yang menyentuh SDK/HTTP penyedia.** Ollama + Gemini |
| `summarizer/schema.py` | Skema output (Pydantic) — bentuknya mengikuti tabel DB nanti |
| `summarizer/prompts.py` | **Semua teks prompt.** File yang paling sering diubah |
| `summarizer/pipeline.py` | Urutan tahap. Tidak tahu penyedia mana yang aktif |
| `summarizer/validasi.py` | Pemeriksaan kewarasan output + deteksi entitas mengarang |
| `summarizer/laporan_mingguan.py` | Sintesis ringkasan+saran per matra lalu roll-up keseluruhan |
| `run.py` | CLI untuk memproses satu file artikel |
| `notebooks/` | Eksplorasi & penyetelan prompt |
| `data/input/` | Artikel uji (.txt: baris 1 = judul, sisanya = isi) |
| `data/output/` | Hasil JSON (tidak ikut ter-commit) |

## Alur pipeline

```
teks artikel
   ├─ Tahap 0  model kecil → relevan? + matra + confidence
   ├─ Tahap 1  model besar → fakta (what/who/when/where/why/how)  [internal]
   └─ Tahap 2  model besar → ringkasan_inti + entitas_alutsista   [ke user]
```

Tahap 1 bukan untuk ditampilkan — fungsinya sebagai langkah verifikasi supaya
fakta kunci tidak terlewat saat Tahap 2 menulis, dan sebagai dasar evaluasi
rubrik akurasi.

## Pilihan penyedia & model

Penyedia aktif: **Ollama** — model open-weight yang dijalankan sendiri di
infrastruktur lokal, bukan API pihak ketiga. Tiga alasan yang berlaku untuk
konfigurasi ini:

1. **Kuota.** Tidak ada batas request harian — yang membatasi volume
   pemrosesan hanya waktu inferensi (lihat tabel waktu di bawah).
2. **Biaya.** Tidak ada tagihan per token; biayanya perangkat keras yang
   memang harus disediakan instansi.
3. **Kedaulatan data.** Teks berita tidak keluar dari mesin sendiri —
   pertimbangan yang wajar untuk sistem OSINT pertahanan.

(Riwayat lengkap kenapa konfigurasi ini yang dipilih — termasuk penyedia lain
yang sempat dicoba — ada di bagian "Penyedia alternatif" di bawah dan di
`lainnya/RIWAYAT-PROYEK.md`.)

| Tahap | Model | Alasan |
|---|---|---|
| Klasifikasi matra & filter | `qwen3:4b` | Volume tinggi (semua hasil crawl), tugas sederhana, harus cepat |
| Ekstraksi fakta + ringkasan | `qwen3:8b` | Hanya untuk artikel yang lolos filter; butuh pemahaman konteks & kualitas tulisan Indonesia |

Pemisahan dua tier dipertahankan walau di Ollama keduanya sama-sama gratis:
yang jadi biaya sekarang bukan uang, melainkan **waktu inferensi**.

Bisa di-override lewat `.env` tanpa mengubah kode.

### Kenapa 8B untuk ringkasan, bukan 4B

Diuji berdampingan pada kelemahan yang sudah terukur di 4B:

| | `qwen3:4b` | `qwen3:8b` |
|---|---|---|
| Waktu per artikel | ~15 detik | ~63 detik |
| Campur bahasa (sumber Inggris) | tersisa "president", "landmark" | **bersih** |
| Aturan entitas dipatuhi | nama program/UU lolos | **patuh** |
| Angka spesifikasi termuat | 4 dari 8 | 3 dari 8 |

8B menutup dua kelemahan yang paling merusak kualitas ringkasan; 4B unggul
hanya pada kecepatan. Untuk crawler yang berjalan sekali sehari, 63 detik per
artikel bukan kendala — 20 artikel selesai dalam ~20 menit.

4B tetap dipakai untuk **klasifikasi**, karena tahap itu dijalankan ke SEMUA
hasil crawl (bukan hanya yang lolos filter) dan hasilnya terbukti identik
dengan 8B pada pengujian.

Kelengkapan detail teknis masih lemah di keduanya (hanya 3-4 dari 8 angka
spesifikasi termuat). Ini pekerjaan prompt berikutnya, bukan soal ukuran model.

### Temuan pengukuran (bukan asumsi)

Tiga hal yang hanya ketahuan setelah diukur langsung, dan semuanya mengubah
konfigurasi:

**1. Mode thinking justru merugikan.** Qwen3 menulis penalaran panjang sebelum
menjawab. Diukur pada `qwen3:4b`, artikel Menhan, tugas klasifikasi:

| | `think=True` (bawaan) | `think=False` |
|---|---|---|
| Waktu | 32,6 detik | **2,5 detik** |
| Penalaran dibuang | 6.275 karakter | 0 |
| Hasil klasifikasi | lintas-matra, 0.95 | lintas-matra, 0.95 (identik) |

Bukan cuma soal kecepatan — dengan thinking menyala, ekstraksi fakta **rusak**:
`what` terisi tanggal, `when` terisi jam saja, dan seluruh nilai keluar dalam
bahasa Inggris. Dimatikan lewat `OLLAMA_THINK` (bawaan: mati).

**2. Structured output menjamin bentuk, bukan isi.** Skema Pydantic selalu
tervalidasi, tetapi model kecil sesekali gagal total secara acak dengan output
yang *terlihat* sah — satu artikel menghasilkan `ringkasan_inti` berisi judul
artikel saja (82 karakter). Diulang, artikel yang sama menghasilkan ringkasan
wajar. Karena itu ada `validasi.py` + pengulangan otomatis.

**3. Contoh di dalam prompt disalin mentah oleh model kecil.** Daftar contoh
nama alutsista yang ditulis untuk memperjelas maksud justru muncul sebagai
jawaban: berita RUU AS-Israel dan berita Ukraina-Saudi sama-sama menghasilkan
`["Dassault Rafale", "Iron Dome", "CN-235"]`, nama yang tidak ada di keduanya.
Contoh konkret dicabut, dan `validasi.entitas_mengarang()` kini membuktikan
kepatuhan alih-alih mengharapkannya.

Pelajaran umum untuk model yang dijalankan sendiri: **prompt hanya meminta,
pemeriksaan yang membuktikan.** Selisih itu tidak terasa dengan model frontier,
tetapi menentukan dengan model 4-8B.

### Kebutuhan perangkat keras

Untuk pengajuan ke instansi — angka dari mesin pengembangan saat ini:

| Komponen | Mesin pengembangan | Catatan untuk server |
|---|---|---|
| GPU | RTX 4050 Laptop, 6 GB VRAM | Model 8B kuantisasi Q4 butuh ~5 GB; 16 GB VRAM membuka model 20-30B |
| RAM | 24 GB | Cukup; layer yang tidak muat di VRAM di-offload ke sini (lebih lambat) |
| Disk | ~5 GB untuk dua model | Model besar bisa 15-40 GB |

Perpindahan ke server instansi **tidak mengubah kode** — cukup ganti
`OLLAMA_HOST` di `.env` ke alamat server (lihat "Kalau nanti pindah
penyedia/host" di bawah).

## Penyedia alternatif (Gemini) — untuk pembanding evaluasi

Set `PENYEDIA=gemini` di `.env` untuk menjalankannya. Baseline skor rubrik
yang ada dihasilkan olehnya (`data/eval/hasil_evaluasi_baseline_gemini.csv`),
jadi kemampuan menjalankan ulang masih diperlukan untuk perbandingan yang
adil. Bukan konfigurasi yang dipakai produksi — batasannya dicatat di bawah
supaya tidak diulangi kalau suatu saat dipertimbangkan lagi.

| Tahap | Model lama |
|---|---|
| Klasifikasi | `gemini-3.5-flash-lite` |
| Ekstraksi + ringkasan | `gemini-3.6-flash` |

**Batas free tier** (dikonfirmasi lewat dashboard resmi ai.dev/rate-limit):

| Model | RPM (per menit) | RPD (per hari) | TPM |
|---|---|---|---|
| `gemini-3.5-flash` / `gemini-3.6-flash` (tier kuat) | 5 | **20** | 250K |
| `gemini-3.5-flash-lite` / `gemini-3.1-flash-lite` | 15 | **500** | 250K |

Tier kuat (dipakai `MODEL_RINGKASAN`) **25x lebih ketat** RPD-nya dan **3x**
lebih ketat RPM-nya dibanding tier lite (dipakai `MODEL_KLASIFIKASI`). Dua
request/artikel (ekstraksi + ringkasan) di tier kuat → **~10 artikel/hari**
maksimum, tidak cukup untuk crawler yang jalan tiap hari dengan lebih dari
10 sumber berita — kecuali tahap ringkasan juga diturunkan ke varian lite
(trade-off kualitas vs kuota, lihat diskusi di
`lainnya/CATATAN-SIKLUS-2.md`). RPM 5 juga berarti pemrosesan tidak boleh
terlalu cepat beruntun walau RPD masih tersisa.

**`gemini-2.5-flash` BUKAN pengganti yang kompatibel** untuk model tier kuat:
model ini tidak mendukung `response_format` terstruktur lewat Interactions
API — baris ini mengembalikan teks bebas berformat markdown, bukan JSON,
sehingga `schema.model_validate_json()` gagal total. Kalau kuota
`3.x-flash` habis, jangan asumsikan model Gemini lain otomatis bisa
menggantikan tanpa verifikasi — hanya keluarga `3.x-flash` yang sudah
terverifikasi mendukung structured output di pipeline ini.

Catatan teknis: SDK memakai **Interactions API** (`client.interactions.create`),
bukan `generate_content` seperti pada tutorial Gemini yang lebih lama.

## Kalau nanti pindah penyedia/host

Seluruh kode yang menyentuh SDK/HTTP penyedia terkurung di
`summarizer/penyedia.py`. Ada tiga tingkat perpindahan, dari yang paling murah:

| Skenario | Yang diubah |
|---|---|
| Pindah ke server instansi (Ollama juga) | `OLLAMA_HOST` di `.env`. **Kode tidak disentuh.** |
| Ganti model | `MODEL_KLASIFIKASI` / `MODEL_RINGKASAN` di `.env` |
| Ganti runtime (mis. vLLM/TGI) atau kembali ke API berbayar | Tambah satu kelas di `penyedia.py` + daftarkan di `buat_penyedia()` |

`prompts.py` dan `schema.py` tidak tersentuh di ketiga skenario, jadi hasil
penyetelan prompt dan struktur data tidak hilang saat berganti penyedia —
relevan terutama untuk skenario paling mungkin ke depan: berpindah host saat
sistem ini diserahkan ke instansi (`OLLAMA_HOST` saja yang berubah).

## Catatan

- `data/input/contoh-berita.txt` adalah **data uji fiktif**, hanya untuk memastikan
  pipeline berjalan. Ganti dengan artikel asli sebelum evaluasi kualitas.
- Setiap artikel asli sebaiknya dicatat `url_asli`, `nama_media`, dan
  `tanggal_akses`-nya sejak sekarang — akan dibutuhkan di Siklus 2 dan untuk
  halaman "Tentang Data".
