# Web-Berita_TekMil

Web dashboard yang mengumpulkan, meringkas dengan AI, dan memvisualisasikan
berita teknologi pertahanan internasional dari negara-negara mitra kerja sama
militer Indonesia. Dikembangkan sebagai tugas akhir/skripsi, dengan potensi
pengembangan lanjutan sebagai tool internal Pussiber.

Spesifikasi lengkap ada di
[project-brief-dashboard-berita-pertahanan-v3.md](project-brief-dashboard-berita-pertahanan-v3.md).
Ringkasan keadaan proyek per iterasi ada di [RECAP-PROJECT.md](RECAP-PROJECT.md).

## Struktur repo

| Folder | Isi | Status |
|---|---|---|
| [`AI/`](AI/README.md) | Modul AI summarizer — ekstraksi fakta, ringkasan inti, klasifikasi matra & bentuk kerja sama | Iterasi 1 selesai. Penyedia: **Ollama lokal** (`qwen3:4b` klasifikasi + `qwen3:8b` ringkasan). Skor rubrik untuk konfigurasi ini **belum diisi** |
| [`backend/`](backend/README.md) | FastAPI + PostgreSQL + crawler (RSS, halaman artikel, GDELT) | Iterasi 2 & 4 berjalan. API publik + endpoint admin sudah jalan; penjadwal harian sudah ada |
| [`frontend/`](frontend/README.md) | Dashboard Next.js — globe 3D, filter, panel admin | Iterasi 3 & 5 selesai. Tersambung penuh ke backend, tanpa data dummy |

## Penyedia AI

Proyek ini berganti penyedia dua kali, dan alasannya tercatat di
[`AI/README.md`](AI/README.md):

**Claude API → Gemini → Ollama lokal.** Yang terakhir dipilih karena tidak
menuntut akun berbayar maupun kuota harian, dan karena teks berita tidak perlu
dikirim keluar mesin — pertimbangan yang berbeda bobotnya kalau sistem ini
nanti dipakai instansi.

Konsekuensinya: menjalankan pipeline AI butuh Ollama hidup di mesin yang sama,
bukan API key.

## SDLC

Iterative-Incremental (Agile, gaya Kanban) — lihat brief bagian 11-12 untuk
daftar iterasi dan alasan pemilihan metodologi.

| Iterasi | Status |
|---|---|
| 1 — Proof of Concept AI | selesai |
| 2 — Pipeline Data Inti | selesai |
| 3 — Dashboard + Akses Admin | selesai |
| 4 — Perluasan Data | berjalan |
| 5 — Globe 3D & Heatmap | selesai (lebih awal dari urutan brief) |
| 6 — Evaluasi formal | belum |

Catatan review per increment ada di masing-masing sub-folder, mis.
[`backend/CATATAN-ITERASI-2.md`](backend/CATATAN-ITERASI-2.md).

## Setup

Tiap sub-proyek punya README, `.venv`/`node_modules`, dan `.env` sendiri.
Urutan yang paling lancar:

```powershell
# 1. Database
cd backend
docker compose up -d                 # Postgres di host port 5433

# 2. Backend + akun admin
pip install -r requirements.txt
Copy-Item .env.example .env          # isi JWT_SECRET dengan nilai acak
python -m app.seed_admin
uvicorn app.main:app --reload        # http://localhost:8000/docs

# 3. Model AI (sekali saja, ~6 GB)
ollama pull qwen3:4b
ollama pull qwen3:8b

# 4. Frontend
cd ..\frontend
npm install
npm run dev                          # http://localhost:3000
```

Dashboard tetap tampil walau backend mati — halamannya akan menyatakan datanya
tidak termuat, bukan menampilkan layar kosong tanpa penjelasan.
