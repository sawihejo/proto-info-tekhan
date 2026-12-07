# Web-Berita_TekMil

Web dashboard yang mengumpulkan, meringkas dengan AI, dan memvisualisasikan
berita teknologi pertahanan internasional dari negara-negara mitra kerja sama
militer Indonesia. Dikembangkan sebagai bagian dari On the Job Training (OJT),
dengan potensi pengembangan lanjutan sebagai tool internal Pussiber.

Spesifikasi lengkap ada di
[brief/project-brief-dashboard-berita-pertahanan-v3.md](brief/project-brief-dashboard-berita-pertahanan-v3.md).
Ringkasan keadaan proyek per siklus prototipe ada di
[lainnya/RIWAYAT-PROYEK.md](lainnya/RIWAYAT-PROYEK.md).

## Struktur repo

| Folder | Isi | Status |
|---|---|---|
| [`AI/`](AI/README.md) | Modul AI summarizer — ekstraksi fakta, ringkasan inti, klasifikasi matra & bentuk kerja sama, sintesis laporan mingguan | Berjalan lewat Ollama lokal (`qwen3:4b` klasifikasi + `qwen3:8b` ringkasan). Skor rubrik evaluasi formal **belum diisi** |
| [`backend/`](backend/README.md) | FastAPI + PostgreSQL + crawler multi-sumber (RSS, halaman artikel, GDELT), API publik + admin, login 3 peran, penjadwal harian | Lengkap dan berjalan. 11 negara berkata kunci, 11 sumber aktif, jalur GDELT CSV masih manual (belum di penjadwal) |
| [`frontend/`](frontend/README.md) | Dashboard Next.js — peta dunia 2D interaktif, filter, panel admin, login wajib | Lengkap dan berjalan. Tersambung penuh ke backend, tanpa data dummy |

## Penyedia AI

Pipeline AI berjalan di atas **Ollama lokal** (`qwen3:4b` untuk klasifikasi,
`qwen3:8b` untuk ringkasan) — tidak menuntut akun berbayar maupun kuota
harian, dan teks berita tidak pernah dikirim keluar dari mesin yang
menjalankannya. Konsekuensinya: menjalankan pipeline AI butuh Ollama hidup di
mesin yang sama, bukan API key.

Alasan teknis lengkap kenapa konfigurasi ini yang dipakai (termasuk penyedia
lain yang sempat dievaluasi) ada di [`AI/README.md`](AI/README.md).

## SDLC

Rapid Application Development (RAD) — lihat brief bagian 11-12 untuk daftar
siklus prototipe dan alasan pemilihan metodologi.

| Siklus Prototipe | Status |
|---|---|
| 1 — Proof of Concept AI | selesai |
| 2 — Pipeline Data Inti | selesai |
| 3 — Dashboard + Akses Admin | selesai |
| 4 — Perluasan Data | selesai |
| 5 — Visualisasi peta interaktif + heatmap | selesai. Rencana awal globe 3D, direvisi jadi peta 2D pada Siklus 6 (lihat alasan teknis di [`frontend/README.md`](frontend/README.md)) |
| 6 — Evaluasi formal + perombakan frontend | perombakan frontend (peta 2D, pisah halaman, login wajib) selesai; evaluasi formal belum |

Tampilan peta saat ini adalah **peta dunia 2D interaktif** (proyeksi Equal
Earth), bukan globe 3D. Catatan review per siklus ada di masing-masing
sub-folder, mis. [`lainnya/CATATAN-SIKLUS-2.md`](lainnya/CATATAN-SIKLUS-2.md).

## Setup

Prasyarat: Python 3.11+, Node.js 20+, Docker (untuk Postgres), dan
[Ollama](https://ollama.com) untuk pipeline AI.

Tiap sub-proyek punya README, `.venv`/`node_modules`, dan `.env` sendiri.
Urutan yang paling lancar:

```powershell
# 1. Database
cd backend
docker compose up -d                 # Postgres di host port 5433

# 2. Backend + akun admin
pip install -r requirements.txt
pip install -r ..\AI/requirements.txt  # backend memakai modul AI sebagai library
Copy-Item .env.example .env          # isi JWT_SECRET dengan nilai acak
Copy-Item ..\AI\.env.example ..\AI\.env   # konfigurasi AI (Ollama / Gemini)
python -m app.seed_admin --username admin --password "PASSWORD-ANDA" --role admin
uvicorn app.main:app --reload        # http://localhost:8000/docs

# 3. Model AI (sekali saja, ~6 GB)
ollama pull qwen3:4b
ollama pull qwen3:8b

# 4. Frontend
cd ..rontend
npm install
npm run dev                          # http://localhost:3000
```

Login dashboard memakai akun yang dibuat di langkah `seed_admin`. Tanpa
`--username/--password`, skrip memakai kredensial bawaan prototipe yang
diketahui publik: **jangan dipakai di luar mesin lokal**. Akun peran lain
(`pengelola`, `pengguna`) dibuat lewat halaman Kelola Akun atau dengan
`--role` yang sama.

Dashboard tetap tampil walau backend mati: halamannya akan menyatakan datanya
tidak termuat, bukan menampilkan layar kosong tanpa penjelasan.
