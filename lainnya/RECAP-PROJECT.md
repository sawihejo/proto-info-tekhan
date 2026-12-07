# Recap Proyek: Web Dashboard Berita Teknologi Pertahanan (Web-Berita_TekMil)

> Dokumen ini dibuat untuk diteruskan ke sesi/AI lain sebagai konteks penuh proyek.
> Sumber utama: `project-brief-dashboard-berita-pertahanan-v3.md` (dilampirkan penuh
> di bagian bawah) + progres implementasi aktual sampai saat ini.
>
> **Catatan (16 September 2026):** dokumen ini adalah snapshot lama (progres
> Siklus 1-3). Untuk riwayat lengkap sampai Siklus 6 dan status terkini, lihat
> [`RIWAYAT-PROYEK.md`](RIWAYAT-PROYEK.md) — dokumen ini dipertahankan sebagai
> arsip, terminologinya sudah disesuaikan ke RAD/OJT tapi isinya tidak
> diperbarui lebih lanjut.

---

## 1. Apa proyek ini

Web dashboard yang mengumpulkan, meringkas (pakai AI), dan memvisualisasikan
berita teknologi pertahanan dari 10 negara mitra kerja sama militer Indonesia,
dalam bentuk globe 3D interaktif dengan heatmap. Dikerjakan sebagai bagian dari
On the Job Training (OJT), dengan potensi jadi tool operasional internal
**Pussiber** (institusi pengguna, disebutkan di brief §1 & §14).

**Prinsip inti**: sistem OSINT murni — hanya mengagregasi berita yang sudah
publik, tidak ada akses data tertutup. Setiap berita menyimpan `url_asli`,
`nama_media`, `tanggal_akses` sebagai link ke sumber, bukan reproduksi teks.

## 2. Struktur & metodologi

Tiga sub-proyek paralel, satu repo git (`Web-Berita_TekMil`):

| Folder | Siklus Prototipe | Isi |
|---|---|---|
| `AI/` | Siklus 1 | Pipeline AI summarizer — Proof of Concept |
| `backend/` | Siklus 2 | FastAPI + PostgreSQL + crawler |
| `frontend/` | Siklus 3 | Next.js dashboard |

SDLC: **Rapid Application Development (RAD)** — dipilih karena requirement
masih cair dan ada komponen eksperimental (akurasi AI belum diketahui di awal),
cocok dengan filosofi RAD membangun prototipe cepat lalu menyempurnakannya
lewat siklus berulang bersama pembimbing. Lihat brief §11 untuk alasan lengkap.

Enam siklus prototipe direncanakan (brief §12): PoC AI → Pipeline data inti →
Dashboard dasar+admin → Perluasan data → Globe 3D+heatmap → Evaluasi formal.
**Catatan**: urutan aktual pengerjaan sedikit berbeda dari rencana awal — Siklus
3 (frontend) sempat dikerjakan sebagian sebelum Siklus 2 (backend) tuntas penuh,
karena kebutuhan menunjukkan draft visual ke atasan Pussiber lebih dulu. Ini
sesuai prinsip RAD di brief: daftar kebutuhan boleh disusun ulang berdasarkan
kebutuhan berjalan, bukan urutan kaku.

---

## 3. Status tiap siklus prototipe (per hari ini)

### Siklus 1 — AI Summarizer: **selesai, model final ditetapkan**

- Alur two-stage sesuai brief §6: klasifikasi relevansi/matra → ekstraksi fakta
  internal (what/who/when/where/why/how, tidak ditampilkan ke user) → penyusunan
  `ringkasan_inti` (1-2 paragraf naratif, bukan jawaban 5W1H mekanis).
- **Riwayat penyedia AI**: Claude API (rencana awal brief) → Gemini API →
  **Ollama (model open-weight, self-hosted)**. Alasan pivot terakhir: kuota
  Gemini free-tier cuma ~10 artikel/hari (RPD 20 di tier kuat), tidak cukup untuk
  crawler harian; plus pertimbangan biaya dan kedaulatan data untuk konteks
  institusi pertahanan.
- **Model final**: `qwen3:4b` untuk klasifikasi (jalan ke semua hasil crawl),
  `qwen3:8b` untuk ekstraksi fakta + ringkasan (hanya artikel yang lolos filter).
  Diputuskan lewat pengujian berdampingan — 8b terbukti menutup dua kelemahan 4b
  yang paling merusak (campur bahasa Indonesia-Inggris, pelanggaran aturan
  entitas), dengan biaya kecepatan yang wajar untuk crawler sekali sehari (~63
  detik/artikel vs ~15 detik).
- **Temuan evaluasi penting**: rubrik (`AI/data/eval/rubrik.md`) menandai
  "atribusi terjaga" sebagai prioritas tertinggi. Baseline Gemini gagal pada 3
  dari 5 artikel uji (klaim pejabat/analis ditulis sebagai fakta objektif tanpa
  atribusi). Prompt sudah direvisi dengan aturan WAJIB eksplisit + lapisan
  validasi otomatis (`summarizer/validasi.py`) yang mendeteksi ringkasan cacat
  (terlalu pendek, mengulang judul, entitas alutsista yang dikarang) dan
  memicu percobaan ulang otomatis sebelum hasil dipakai.
- **Arsitektur penyedia**: seluruh kode yang menyentuh SDK/HTTP penyedia AI
  terkurung di satu file (`summarizer/penyedia.py`). Pindah dari mesin
  pengembangan ke server instansi nanti cukup ganti `OLLAMA_HOST` di `.env` —
  kode tidak disentuh. Kebutuhan perangkat keras minimum didokumentasikan di
  `AI/README.md` untuk bahan pengajuan ke Pussiber.
- **Belum selesai**: kelengkapan detail teknis di ringkasan masih lemah (hanya
  3-4 dari 8 angka spesifikasi termuat pada artikel spesifikasi alutsista) —
  ini pekerjaan prompt lanjutan. Kolom skor rubrik formal (`hasil_evaluasi.csv`)
  belum diisi untuk konfigurasi Ollama final (baseline Gemini tersimpan
  terpisah di `hasil_evaluasi_baseline_gemini.csv` sebagai pembanding).

### Siklus 2 — Backend & Crawler: **pipeline end-to-end jalan**

- FastAPI + SQLAlchemy 2.0 + PostgreSQL (Docker, host port 5433 — 5432 dipakai
  PostgreSQL lokal yang sudah ada di mesin dev).
- Pipeline dua fase (`ingest()` lalu `proses_ai()`), memisahkan kerja
  deterministik (RSS → filter negara → dedup → simpan DB) dari kerja AI, dengan
  state machine `status_ai` (`menunggu`/`selesai`/`gagal`) yang membedakan
  kegagalan **sementara** (kuota/jaringan/model belum diunduh — otomatis dicoba
  lagi) dari kegagalan **permanen**.
- Filter negara dua tingkat (nama platform vs nama perusahaan) — hasil dari
  temuan false-positive nyata ("Thales Australia" ke-filter lolos padahal isi
  artikel sepenuhnya soal Australia, bukan Prancis). Presisi filter naik dari
  80% ke 100% pada pengujian terhadap artikel nyata di DB.
- Diuji end-to-end sekali penuh: RSS → filter → dedup → DB → AI → DB, hasil
  `berhasil: 5, ditunda: 0, gagal: 0`.
- **Belum dikerjakan**: perluasan cakupan negara/matra (brief §12 Siklus 4),
  APScheduler untuk penjadwalan otomatis (baru dijalankan manual via CLI),
  autentikasi admin (`python-jose`+`passlib`, sengaja **di-hold** atas
  permintaan eksplisit — lihat §5 di bawah).

### Siklus 3 — Frontend Dashboard: **draft visual selesai untuk 3 dari 4 revisi**

Revisi yang diminta (4 poin), status masing-masing:

1. ✅ **Mode gelap/terang + switch** — `PenyediaTema` (React
   `useSyncExternalStore`), toggle 3-opsi (Sistem/Terang/Gelap), anti-flash
   lewat inline script di `<head>`, palet CSS terpisah untuk kedua mode.
2. ✅ **Filter jadi dropdown** — komponen `Dropdown` hand-rolled (konsisten
   dengan konvensi proyek: tanpa library UI eksternal), multi-select dengan
   checklist + "Pilih semua/Bersihkan".
3. ✅ **Responsif mobile/tablet** — diaudit & diperbaiki di seluruh halaman
   (padding, grid, ukuran globe, tipografi), diverifikasi visual lewat
   Playwright di beberapa breakpoint (desktop/tablet/mobile) plus dark mode.
4. ⏸️ **Ganti data dummy dengan data nyata** — **SENGAJA DITUNDA**, atas
   instruksi eksplisit user ("Simpan dulu, cukup sampai sini"). Ini item
   terakhir yang tersisa untuk Siklus 3, menunggu instruksi lanjut.

**Fitur admin/login**: **di-hold** — bukan prioritas saat ini per instruksi user,
belum dikerjakan sama sekali (form input manual, JWT auth di brief §8-9).

---

## 4. Keputusan teknis kunci yang perlu diketahui AI/sesi lain

- **Bahasa kode & komentar**: seluruh penamaan variabel/fungsi, komentar, dan
  dokumentasi ditulis dalam **Bahasa Indonesia** secara konsisten di ketiga
  sub-proyek — ini konvensi yang sudah mapan, bukan pilihan acak per file.
- **Tidak ada library UI eksternal di frontend** — semua komponen (Card, Pill,
  Tag, Dropdown, ThemeToggle) di-hand-roll di atas Tailwind, gaya neumorphic
  (`neu`, `neu-in`, `neu-press` classes).
- **`AI/` diimpor langsung sebagai library Python in-process oleh
  `backend/crawler/pipeline_harian.py`** (bukan lewat HTTP service terpisah) —
  jadi `AI/.env` adalah satu-satunya sumber kebenaran untuk konfigurasi AI,
  `backend/.env` sengaja tidak menduplikasinya.
- **Skema Pydantic sengaja pakai `Literal`, bukan `Enum`** — supaya JSON Schema
  yang dihasilkan datar (tanpa `$ref`/`$defs`), yang penting untuk dukungan
  constrained decoding di penyedia AI mana pun (baik Gemini maupun Ollama).
- **`OLLAMA_MODELS` diarahkan ke drive terpisah** dari sistem (drive sistem
  sempat nyaris penuh) — relevan diketahui bila menyiapkan mesin baru.

## 5. Keputusan/preferensi eksplisit dari user (jangan diasumsikan berubah)

- Fitur admin/login: **hold**, jangan dikerjakan tanpa instruksi eksplisit.
- Item "ganti data dummy dengan data nyata": **hold**, tunggu instruksi lanjut.
- Prinsip kerja yang diminta user: **selalu tanya dulu sebelum mengedit** kalau
  ada saran/opsi yang perlu dipilih, terutama untuk perubahan yang berdampak
  besar (mis. ganti penyedia AI, ganti struktur data).
- Pertimbangan institusional eksplisit: user mengangkat kekhawatiran soal
  bagaimana sistem ini akan dipakai instansi (Pussiber) nanti — ini yang
  mendasari keputusan pivot ke Ollama self-hosted (tidak bergantung akun/ToS
  pihak ketiga, data tidak keluar mesin sendiri).

## 6. Hal yang masih perlu dikoordinasikan (dari brief §14, masih terbuka)

- Konfirmasi apakah proyek murni OJT atau juga diarahkan jadi tool
  operasional Pussiber — berdampak ke keputusan akses/auth lanjutan.
- Konfirmasi preferensi institusional soal negara/matra prioritas dari 10
  negara yang diusulkan (brief §3).
- Konfirmasi akses ke database Buku Putih Pertahanan negara-negara terkait.
- Validasi ketersediaan volume berita aktual per negara sebelum finalisasi
  daftar 10 negara.

---

## 7. Lampiran: Project Brief v3 (lengkap, referensi utama)

> Ini adalah dokumen sumber yang dilampirkan user. Bagian AI/NLP di brief asli
> sudah direvisi langsung di file untuk mencatat pivot Claude→Gemini→Ollama
> (lihat §5 brief di bawah, ditandai "Direvisi Agustus 2026").

### 1. Ringkasan Proyek

Web dashboard yang mengumpulkan, meringkas, dan memvisualisasikan berita teknologi
pertahanan dari berbagai negara mitra kerja sama militer Indonesia, dalam bentuk
peta/globe interaktif dengan heatmap. Proyek ini dikembangkan sebagai bagian dari
On the Job Training (OJT), dengan potensi pengembangan lanjutan sebagai tool internal
Pussiber.

### 2. Ruang Lingkup (Scope)

| Aspek | Ketentuan |
|---|---|
| Cakupan geografis (prototipe) | 10 negara dengan kerja sama militer aktif bersama Indonesia |
| Cakupan matra | **Darat, Laut, Udara, Siber** (4 kategori — matra Antariksa dikeluarkan) |
| Fokus konten | Teknologi pertahanan: akuisisi alutsista, uji coba senjata, kerja sama pertahanan (aspek teknis), kebijakan ekspor-impor alutsista. **Bukan** highlight isu diplomatik semata. |
| Kriteria inklusi berita | Berita harus menyebut entitas konkret: nama sistem senjata/platform, spesifikasi teknis, atau nilai/isi kontrak pengadaan — bukan sekadar disebut di judul |
| Kriteria "kerja sama militer" | Dibatasi ke 3 bentuk: (1) latihan militer bersama, (2) pengadaan/transfer alutsista, (3) perjanjian kerja sama pertahanan resmi berdimensi teknis. Pendidikan militer/pertukaran taruna dikecualikan. |
| Rentang waktu data | Rentang utama volume/heatmap: Januari 2025–Hari ini; filter default tampilan: 1 Januari 2026–Hari ini |
| Basis referensi/taksonomi | Buku Putih Pertahanan tiap negara (skema klasifikasi, bukan sumber berita utama) |
| Sumber data berita | RSS resmi, GDELT Project API, media spesialis pertahanan (Janes, Defense News, The Diplomat, Naval News), kanal resmi kemhan/militer, input manual admin |

### 3. Daftar 10 Negara Prototipe

1. **Amerika Serikat** — Major Defense Cooperation Partnership (MDCP, April 2026)
2. **Prancis** — jet Rafale, kapal selam Scorpene (Naval Group–PT PAL), Thales–PT Len
3. **Turki** — jet KAAN gen 5.0, Tank Kaplan MT (Harimau), drone Anka, kapal selam Reis/Attack
4. **Korea Selatan** — jet KF-21 Boramae, kapal selam (PT PAL–Daewoo/Hanwha)
5. **Rusia** — potensi Su-57 & S-400, kerja sama historis era Soviet
6. **India** — rudal BrahMos
7. **Qatar** — kerja sama strategis Barzan Holdings
8. **Italia** — kapal PPA (Fincantieri), hibah kapal induk Giuseppe Garibaldi
9. **Tiongkok** — mitra kerja sama aktif Indo-Pasifik
10. **Australia** — latihan Komodo, Lombok Treaty

### 4. Prinsip Etika & Legal

- Murni OSINT — hanya info yang sudah publik, tidak ada akses data tertutup.
- Cek `robots.txt`/ToS tiap sumber sebelum scraping; prioritaskan RSS/API resmi.
- Simpan `url_asli`, `nama_media`, `tanggal_akses` — link ke sumber, bukan reproduksi.
- Halaman "Tentang Data" wajib: transparansi sumber, cakupan, tanggal crawl,
  disclaimer AI-generated, indikator asal input (crawler vs manual).
- Rate limiting: 1x crawl/hari per sumber, jeda 2-3 detik antar-request.

### 5. Tech Stack

**Frontend**: Next.js (React), react-globe.gl (Three.js), Tailwind CSS, Recharts.

**Backend**: FastAPI (Python), APScheduler (prototipe)/Celery+Redis (lanjut),
JWT auth (`python-jose`+`passlib`/bcrypt).

**Database**: PostgreSQL + PostGIS, Redis (cache/queue), pgvector (opsional, lanjut).

**AI/NLP** *(direvisi Agustus 2026 — lihat §3 recap di atas untuk detail)*:
Ollama (self-hosted open-weight), `qwen3:4b` (klasifikasi) + `qwen3:8b`
(ringkasan). Brief awal menyebut Claude API; berpindah Claude→Gemini→Ollama.

**Crawling/Ingestion**: `feedparser` (RSS), Playwright (situs JS-heavy), GDELT API.

**Deployment (prototipe)**: Frontend di Vercel; Backend+DB di Railway/Render;
VPS kecil (DigitalOcean/Kontabo) jika scraping intensif diperlukan.

### 6. Desain AI Summary — Ringkasan Inti Berita

Bukan 5W1H mekanis. Alur two-stage:
1. **Ekstraksi fakta internal** (tidak ditampilkan) — aktor, tindakan, waktu,
   lokasi, sebagai verifikasi supaya tidak ada fakta kunci terlewat.
2. **Penyusunan ringkasan inti** — 1-2 paragraf: inti peristiwa + signifikansi
   (kelanjutan kerja sama, dampak kapabilitas militer, implikasi strategis),
   tanpa terikat urutan formulir 5W1H.

Field database `ringkasan_paragraf` → **`ringkasan_inti`**. Field faktual
individual (`what`..`how`) dipertahankan di backend untuk filtering/pencarian/
evaluasi, bukan ditampilkan literal ke user.

### 7. Skema Database (Minimum Viable, v3)

```sql
users (id, username, password_hash, role)  -- role: 'admin'; viewer tanpa akun

sumber (id, nama_media, negara_asal, tier_kredibilitas, url_rss)

berita (
  id, judul, url, tanggal_terbit, tanggal_crawl, teks_mentah, bahasa,
  sumber_id, hash_dedup,
  asal_input,        -- 'crawler' | 'admin_input'
  ditambahkan_oleh    -- nullable, FK ke users.id
)

berita_negara (berita_id, negara_id, role)  -- many-to-many

ringkasan_berita (
  berita_id,
  what, who, when, where, why, how,
  ringkasan_inti,
  dihasilkan_pada, model_versi
)

klasifikasi (berita_id, matra, confidence_score)

entitas_alutsista (id, nama, jenis, negara_asal)
berita_entitas (berita_id, entitas_id)

negara (id, nama, kode_iso, koordinat_lat, koordinat_lng)
```

Dedup prototipe: hash judul+tanggal (embedding baru relevan di fase lanjut).
Tier sumber: Resmi / Spesialis Pertahanan / Media Umum.

### 8. Fitur Utama Dashboard

1. Globe 3D interaktif dengan heatmap (warna makin gelap = makin banyak berita).
2. Hover negara → highlight + headline terkait.
3. Klik berita → ringkasan inti (1-2 paragraf).
4. Filter: rentang tanggal, matra (multi-select), negara.
5. Halaman "Tentang Data".
6. Panel Admin (setelah login): form tambah berita manual (judul, sumber, link,
   tanggal, negara, matra, teks bebas) → otomatis diproses lewat pipeline AI
   yang sama seperti crawler; admin bisa lihat/edit daftar berita.

### 9. Autentikasi & Role

2 kategori: `admin` (JWT, 1 akun prototipe), `viewer` (publik, read-only, tanpa
akun). Tidak ada registrasi mandiri/verifikasi email/forgot-password di prototipe.

### 10. Metodologi Evaluasi

- 50-100 sampel berita dengan ringkasan manual (ground truth).
- Rubrik kualitatif skala 1-5: akurasi fakta, kelengkapan, kejelasan
  signifikansi/inti berita (bukan sekadar cek kelengkapan 5W1H).
- Evaluasi klasifikasi matra: confusion matrix (precision/recall, 4 kategori).

### 11. SDLC: Rapid Application Development (RAD)

Requirement cair + komponen eksperimental (akurasi AI belum diketahui) → RAD
cocok karena menekankan prototipe kerja cepat, disempurnakan lewat siklus
berulang bersama pembimbing. Review per akhir siklus prototipe, bukan sprint
formal. Daftar kebutuhan cair, urutan bisa berubah sesuai hasil review.

### 12. Daftar Kebutuhan Fitur & Siklus Prototipe

| Siklus Prototipe | Tujuan Siklus | Deliverable |
|---|---|---|
| 1 — PoC | Validasi alur inti: 1 berita → AI → ringkasan inti | Script Python + contoh JSON |
| 2 — Pipeline Data Inti | Crawling + penyimpanan cakupan sempit (1 negara, 1 matra, ~20-30 berita) | Backend FastAPI+PostgreSQL end-to-end |
| 3 — Dashboard Dasar+Admin | Peta 2D + list berita; admin login & input manual | Web app fungsional (lokal) + panel admin |
| 4 — Perluasan Data | 4 matra penuh Indonesia, lalu negara mitra lain | Dataset multi-negara + evaluasi klasifikasi awal |
| 5 — Globe 3D & Heatmap | Peta 2D → globe interaktif + heatmap + hover | Fitur visual utama selesai |
| 6 — Evaluasi & Penyempurnaan | Evaluasi formal end-to-end, perbaikan | Sistem lengkap + data evaluasi OJT |

### 13. Target Langkah Berikutnya (dari brief asli)

Memulai Siklus 1: script Python 1 artikel → model AI (prompt dua tahap) →
output JSON (fakta individual + `ringkasan_inti` + klasifikasi matra).

### 14. Hal yang Masih Perlu Dikoordinasikan

- Konfirmasi murni OJT vs juga tool operasional Pussiber.
- Konfirmasi preferensi institusional negara/matra prioritas.
- Konfirmasi akses database Buku Putih Pertahanan.
- Validasi volume berita aktual per negara sebelum finalisasi 10 negara.
