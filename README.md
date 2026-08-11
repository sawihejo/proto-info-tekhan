# Web-Berita_TekMil

Web dashboard yang mengumpulkan, meringkas dengan AI, dan memvisualisasikan
berita teknologi pertahanan internasional dari negara-negara mitra kerja sama
militer Indonesia. Dikembangkan sebagai tugas akhir/skripsi, dengan potensi
pengembangan lanjutan sebagai tool internal Pussiber.

Lihat [project-brief-dashboard-berita-pertahanan-v3.md](project-brief-dashboard-berita-pertahanan-v3.md)
untuk spesifikasi lengkap, dan `brief-pengembangan-ai-summarizer.md` untuk
brief modul AI.

## Struktur repo

| Folder | Isi | Status |
|---|---|---|
| [`AI/`](AI/README.md) | Modul AI summarizer — ekstraksi fakta, ringkasan inti, klasifikasi matra (Gemini API) | Iterasi 1 selesai, checkpoint evaluasi berjalan |
| [`backend/`](backend/README.md) | FastAPI + PostgreSQL + crawler (RSS/GDELT) | Iterasi 2 berjalan (fase ingest teruji, fase AI menunggu kuota) |
| `frontend/` | Dashboard Next.js — globe interaktif, panel admin | Prototipe awal (Iterasi 3/5) |

## SDLC

Iterative-Incremental (Agile, gaya Kanban) — lihat brief bagian 11-12 untuk
daftar iterasi dan alasan pemilihan metodologi. Catatan review per increment
ada di masing-masing sub-folder (mis. `backend/CATATAN-ITERASI-2.md`).

## Setup

Tiap sub-proyek punya README dan `.venv`/`node_modules` sendiri — lihat
README di masing-masing folder untuk langkah setup.
