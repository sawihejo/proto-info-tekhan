# Project Brief: Web Dashboard Berita Teknologi Pertahanan Internasional (v3)

## 1. Ringkasan Proyek

Web dashboard yang mengumpulkan, meringkas, dan memvisualisasikan berita teknologi
pertahanan dari berbagai negara mitra kerja sama militer Indonesia, dalam bentuk
peta/globe interaktif dengan heatmap. Proyek ini dikembangkan sebagai bagian dari
On the Job Training (OJT), dengan potensi pengembangan lanjutan sebagai tool
internal Pussiber.

## 2. Ruang Lingkup (Scope)

| Aspek | Ketentuan |
|---|---|
| Cakupan geografis (prototipe) | 10 negara dengan kerja sama militer aktif bersama Indonesia (lihat daftar di bagian 3) |
| Cakupan matra | **Darat, Laut, Udara, Siber** (4 kategori — matra Antariksa dikeluarkan dari cakupan) |
| Fokus konten | Teknologi pertahanan: akuisisi alutsista, uji coba senjata, kerja sama pertahanan (aspek teknis), kebijakan ekspor-impor alutsista. **Bukan** highlight isu diplomatik semata. |
| Kriteria inklusi berita | Berita harus menyebut entitas konkret: nama sistem senjata/platform, spesifikasi teknis, atau nilai/isi kontrak pengadaan — bukan sekadar disebut di judul |
| Kriteria "kerja sama militer" | Dibatasi ke 3 bentuk: (1) latihan militer bersama (menggunakan teknologi militer), (2) pengadaan/transfer alutsista, (3) perjanjian kerja sama pertahanan resmi (MoU/kesepakatan bilateral berdimensi teknis) yang berfokus pada teknologi. Pendidikan militer/pertukaran taruna dikecualikan karena minim konten teknologi. |
| Rentang waktu data | Dua rentang berlapis: (1) rentang utama untuk volume data/heatmap: **Januari 2025 – Hari ini**; (2) filter default tampilan dashboard: **1 Januari 2026 - Hari ini**, user dapat menggeser filter untuk melihat 2025. |
| Basis referensi/taksonomi | Buku Putih Pertahanan tiap negara (dipakai untuk skema klasifikasi & daftar alutsista dikenal, bukan sumber berita utama) |
| Sumber data berita | RSS resmi, GDELT Project API, media spesialis pertahanan (Janes, Defense News, The Diplomat, Naval News), kanal resmi kementerian pertahanan/militer, input manual admin |

## 3. Daftar 10 Negara Prototipe

Dipilih berdasarkan volume pemberitaan kerja sama militer dengan Indonesia yang
beredar sepanjang 2025-2026. Perlu divalidasi ulang saat crawler mulai berjalan.

1. **Amerika Serikat** — Major Defense Cooperation Partnership (MDCP, April 2026): modernisasi militer, pelatihan, latihan operasional bersama
2. **Prancis** — jet tempur Rafale, kapal selam Scorpene (Naval Group–PT PAL), kerja sama MRO alutsista, produksi bersama Thales–PT Len
3. **Turki** — jet tempur KAAN generasi 5.0, Tank Kaplan MT (Harimau), drone Anka, modernisasi kapal selam kelas Reis/Attack
4. **Korea Selatan** — jet tempur KF-21 Boramae, produksi kapal selam (PT PAL–Daewoo/Hanwha), kemitraan strategis pertahanan-AI
5. **Rusia** — potensi akuisisi Su-57 dan sistem pertahanan udara S-400, kerja sama historis sejak era Soviet
6. **India** — pengadaan rudal BrahMos, bagian dari sistem penangkalan berlapis Indonesia
7. **Qatar** — perjanjian kerja sama strategis dengan Barzan Holdings, joint venture industri pertahanan
8. **Italia** — kapal patroli/tempur PPA (Fincantieri), hibah kapal induk bekas Giuseppe Garibaldi
9. **Tiongkok** — mitra kerja sama pertahanan aktif di tengah dinamika Indo-Pasifik
10. **Australia** — latihan militer bersama rutin (Komodo, dsb.), kerangka kerja sama keamanan Lombok Treaty

## 4. Prinsip Etika & Legal

- Sistem beroperasi murni berbasis **OSINT (Open Source Intelligence)** — hanya
  mengagregasi informasi yang sudah dipublikasikan secara terbuka. Tidak ada akses
  ke data tertutup/rahasia.
- Cek `robots.txt` dan ToS tiap sumber sebelum scraping otomatis; prioritaskan RSS
  resmi dan API (GDELT) di atas scraping langsung.
- Setiap berita menyimpan `url_asli`, `nama_media`, `tanggal_akses` — ditampilkan
  sebagai link ke sumber asli, bukan reproduksi teks penuh.
- Halaman "Tentang Data" wajib ada: transparansi soal sumber, cakupan, tanggal
  crawl terakhir, disclaimer ringkasan AI-generated, dan indikator asal input
  berita (crawler otomatis vs input manual admin).
- Rate limiting crawler: 1x crawl/hari per sumber, jeda antar-request 2-3 detik.

## 5. Tech Stack

### Frontend
- **Next.js (React)** — framework utama dashboard
- **react-globe.gl** (berbasis Three.js) — globe 3D interaktif dengan heatmap negara
- **Tailwind CSS** — styling
- **Recharts** — chart pendukung (timeline, statistik)

### Backend
- **FastAPI (Python)** — REST API
- **APScheduler** (prototipe) / Celery + Redis (fase lanjut) — penjadwalan crawling
- **JWT-based auth** (`python-jose` + `passlib`/bcrypt) — autentikasi admin

### Database
- **PostgreSQL + PostGIS** — data utama & geospasial
- **Redis** — cache & task queue
- (Fase lanjut, opsional) **pgvector** — pencarian semantik antar berita

### AI/NLP

> **Direvisi Agustus 2026.** Brief awal menyebut Claude API. Implementasinya
> berpindah dua kali: Claude → Gemini API → **Ollama (model open-weight,
> dijalankan sendiri)**. Struktur dua tier tetap sama seperti rencana awal;
> yang berubah hanya penyedianya. Riwayat lengkap ada di `AI/README.md`.

- **Ollama** — runtime model open-weight yang dijalankan di infrastruktur sendiri
- Model kecil (`qwen3:4b`) untuk filter relevansi & klasifikasi awal
- Model lebih besar (`qwen3:8b`) untuk ekstraksi fakta & ringkasan final
- `langdetect`/`fasttext` (opsional) — deteksi bahasa sumber

**Alasan berpindah dari API berbayar/free-tier:**

| Pertimbangan | Konsekuensi |
|---|---|
| Kuota | Free tier Gemini (RPD 20 di tier kuat) hanya memuat ~10 artikel/hari — di bawah kebutuhan crawler harian sejak Siklus 2 |
| Biaya | Tidak ada tagihan per token; biaya berpindah ke perangkat keras yang memang harus disediakan instansi |
| Kedaulatan data | Teks berita tidak dikirim ke server pihak ketiga — relevan untuk sistem OSINT pertahanan |
| Ketergantungan | Tidak bergantung pada kebijakan akun/ToS perusahaan luar yang bisa berubah |

**Implikasi untuk serah terima ke instansi:** kode tidak perlu diubah saat
pindah dari mesin pengembangan ke server instansi — cukup mengarahkan
`OLLAMA_HOST` ke alamat server. Kebutuhan perangkat keras minimum
didokumentasikan di `AI/README.md` untuk keperluan pengajuan.

### Crawling/Ingestion
- `feedparser` — RSS feed resmi
- **Playwright** — scraping situs JS-heavy tanpa RSS
- **GDELT API** — agregator berita global dengan geotagging otomatis

### Deployment (prototipe)
- Frontend: **Vercel**
- Backend + DB: **Railway** / **Render**
- VPS kecil (DigitalOcean/Kontabo) jika scraping intensif diperlukan

## 6. Desain AI Summary — Ringkasan Inti Berita (bukan 5W1H mekanis)

**Perubahan filosofi**: ringkasan tidak lagi disusun sebagai jawaban berurutan atas
enam pertanyaan (What/Who/When/Where/Why/How) yang dirangkai jadi kalimat. Model
diarahkan menulis **ringkasan inti** — inti persoalan, konteks, dan signifikansi
berita — dengan gaya seperti ringkasan eksekutif berita pertahanan, bukan formulir
yang dipaksa jadi paragraf.

**Alur two-stage:**
1. **Ekstraksi fakta internal** (tidak ditampilkan ke user) — model tetap
   mengidentifikasi unsur faktual dasar (aktor, tindakan, waktu, lokasi) sebagai
   langkah verifikasi supaya tidak ada fakta kunci yang terlewat.
2. **Penyusunan ringkasan inti** — berdasarkan fakta di langkah 1, model menulis
   1-2 paragraf yang menjelaskan: apa inti peristiwanya, mengapa ini relevan/penting
   dalam konteks pertahanan (misalnya: kelanjutan dari kerja sama sebelumnya,
   dampak terhadap kapabilitas militer, implikasi strategis kawasan), tanpa
   terikat urutan formulir 5W1H.

**Field database berubah nama** dari `ringkasan_paragraf` menjadi
**`ringkasan_inti`** untuk mencerminkan pergeseran ini. Field faktual individual
(`what`, `who`, `when`, `where`, `why`, `how`) tetap dipertahankan di backend —
bukan untuk ditampilkan literal ke user, melainkan untuk keperluan filtering,
pencarian entitas, dan evaluasi rubrik akurasi.

## 7. Skema Database (Minimum Viable, v3)

```sql
users (id, username, password_hash, role)  -- role: 'admin'; viewer tanpa akun (akses publik read-only)

sumber (id, nama_media, negara_asal, tier_kredibilitas, url_rss)

berita (
  id, judul, url, tanggal_terbit, tanggal_crawl, teks_mentah, bahasa,
  sumber_id,
  hash_dedup,
  asal_input,        -- 'crawler' | 'admin_input'
  ditambahkan_oleh    -- nullable, FK ke users.id (null jika dari crawler)
)

berita_negara (berita_id, negara_id, role)  -- many-to-many, role: "pelaku"/"terlibat"

ringkasan_berita (
  berita_id,
  what, who, when, where, why, how,   -- fakta internal, dasar evaluasi rubrik & pencarian
  ringkasan_inti,                      -- TEKS UTAMA ke user: 1-2 paragraf, fokus inti & signifikansi berita
  dihasilkan_pada, model_versi
)

klasifikasi (berita_id, matra, confidence_score)  -- matra: darat | laut | udara | siber

entitas_alutsista (id, nama, jenis, negara_asal)
berita_entitas (berita_id, entitas_id)

negara (id, nama, kode_iso, koordinat_lat, koordinat_lng)
```

**Catatan dedup**: prototipe pakai hash judul+tanggal; kemiripan semantik
(embedding) baru relevan di fase lanjut.
**Tier sumber**: 3 level — Resmi (kemenhan/militer), Spesialis Pertahanan, Media Umum.

## 8. Fitur Utama Dashboard

1. Peta dunia (2D) atau globe 3D interaktif dengan **heatmap** — semakin gelap
   warna, semakin banyak berita dari negara tersebut.
2. **Hover** pada negara → highlight wilayah + tampilkan headline berita terkait.
3. **Klik berita** → tampilkan **ringkasan inti** (1-2 paragraf, fokus esensi & signifikansi).
4. Filter: rentang tanggal (default 2026, bisa digeser ke 2025), matra (4 kategori,
   multi-select), negara.
5. Halaman "Tentang Data" (transparansi, disclaimer AI-generated content, indikator
   asal input berita).
6. **Panel Admin** (setelah login):
   - Form tambah berita manual: judul, sumber, link (opsional), tanggal terbit,
     negara (dropdown), matra (dropdown/checkbox, 4 kategori), dan satu textarea
     bebas untuk teks berita/ringkasan.
   - Setelah submit, teks di textarea otomatis diproses lewat pipeline AI yang
     sama seperti alur crawler (ekstraksi fakta + ringkasan inti + klasifikasi
     matra) — tidak ada toggle terpisah "mode AI vs manual".
   - Admin dapat melihat/mengedit daftar berita yang sudah diinput.

## 9. Autentikasi & Role

- **2 kategori akses**: `admin` (login via JWT, 1 akun untuk prototipe) dan
  `viewer` (dashboard publik, read-only, tanpa perlu akun/login).
- Tidak ada flow registrasi mandiri, verifikasi email, atau forgot-password di
  prototipe.

## 10. Metodologi Evaluasi

- Buat 50-100 sampel berita dengan ringkasan manual (ground truth) untuk validasi.
- Evaluasi ringkasan inti: rubrik kualitatif skala 1-5 mencakup akurasi fakta,
  kelengkapan, **dan kejelasan penyampaian signifikansi/inti berita** (bukan
  sekadar cek kelengkapan unsur 5W1H).
- Evaluasi klasifikasi matra: confusion matrix (precision/recall per kategori,
  4 kategori matra).

## 11. SDLC: Rapid Application Development (RAD)

**Alasan pemilihan:**
- Requirement masih berkembang dan ada komponen eksperimental (akurasi AI belum
  diketahui di awal) → RAD cocok karena menekankan pembuatan prototipe kerja
  secepat mungkin, lalu menyempurnakannya lewat siklus berulang bersama
  pembimbing, alih-alih menunggu spesifikasi lengkap di depan seperti
  Waterfall.
- Dikerjakan solo dengan pembimbing lapangan, bukan tim besar → keterlibatan
  pembimbing yang intensif di setiap siklus (ciri khas RAD) cukup untuk
  transparansi progres tanpa overhead administratif tim besar.
- Review dilakukan per akhir siklus prototipe, memungkinkan arahan baru dari
  atasan Pussiber diakomodasi tanpa mengulang dari nol — sejalan dengan
  filosofi RAD bahwa desain dan konstruksi berjalan berdampingan, bukan
  berurutan kaku.
- Daftar kebutuhan bersifat cair — urutan siklus prototipe dapat disesuaikan
  berdasarkan hasil review, bukan urutan yang mengikat sejak awal seperti
  Waterfall.

## 12. Daftar Kebutuhan Fitur & Siklus Prototipe

**Daftar kebutuhan fitur (belum terikat urutan mutlak, diprioritaskan per siklus berjalan):**

- Crawler RSS/GDELT per negara & matra
- Pipeline AI: ekstraksi fakta + ringkasan inti + klasifikasi matra
- Skema database inti (berita, negara, matra, entitas)
- Dashboard peta 2D
- Autentikasi admin + form input manual
- Globe 3D interaktif + heatmap
- Filter tanggal/matra/negara
- Halaman "Tentang Data"
- Evaluasi formal (rubrik + confusion matrix)

**Struktur tiap siklus prototipe** (mengikuti empat fase RAD — Requirements
Planning, User Design, Construction, Cutover — dipadatkan per siklus):
Perencanaan kebutuhan singkat → Desain bersama pengguna → Konstruksi
(implementasi + pengujian) → Review/Cutover (checkpoint dengan
pembimbing/atasan Pussiber, prototipe yang berjalan diserahkan untuk
ditinjau).

| Siklus Prototipe | Tujuan Siklus | Deliverable (prototipe kerja) |
|---|---|---|
| **Siklus 1 — Proof of Concept** | Validasi alur inti: 1 berita → AI → ringkasan inti | Script Python + contoh output JSON (fakta internal + `ringkasan_inti`) |
| **Siklus 2 — Pipeline Data Inti** | Bangun pipeline crawling + penyimpanan untuk cakupan sempit (1 negara, 1 matra, ~20-30 berita) | Backend FastAPI + PostgreSQL berjalan end-to-end |
| **Siklus 3 — Dashboard Dasar + Akses Admin** | Tampilkan data lewat peta 2D + list berita; admin bisa login & input manual | Web app fungsional (lokal) dengan panel admin |
| **Siklus 4 — Perluasan Data** | Tambah 4 matra penuh untuk Indonesia, lalu perluas bertahap ke negara mitra lain | Dataset representatif multi-negara, evaluasi akurasi klasifikasi awal |
| **Siklus 5 — Globe 3D & Heatmap** | Ganti peta 2D → globe interaktif dengan heatmap dan hover | Fitur visual utama selesai |
| **Siklus 6 — Penyempurnaan Cakupan & Fondasi Pengujian Otomatis** | Menuntaskan kebutuhan Should-Have yang masih berjalan (validasi ulang daftar 10 negara, review manual kata kunci 6 negara baru, tombol promosi kandidat GDELT di panel admin), sekaligus membangun fondasi test suite otomatis untuk backend | Cakupan data tervalidasi, fitur admin lengkap, test suite awal berjalan |

Setiap review di akhir siklus prototipe berpotensi mengubah prioritas
kebutuhan pada siklus berikutnya (misalnya menambah/mengurangi negara,
mengubah kriteria klasifikasi) sesuai prinsip RAD — bukan komitmen kaku dari
awal proyek.

**Catatan tentang evaluasi formal**: rubrik kualitas ringkasan (skala 1-5) dan
confusion matrix klasifikasi matra (bagian 10) tidak dijadikan siklus
tersendiri, karena tahap **Konstruksi (termasuk Pengujian)** sudah melekat di
struktur tiap siklus (lihat di atas). Evaluasi formal dikerjakan sebagai
bagian dari tahap Pengujian pada siklus berjalan begitu volume data dan
cakupan fitur cukup matang untuk diukur (paling awal mulai Siklus 6), bukan
menunggu siklus akhir yang terpisah.

## 13. Target Langkah Berikutnya

Memulai **Siklus 1**: script Python yang mengambil 1 artikel berita pertahanan
(input manual/link), mengirimkannya ke model AI dengan prompt dua tahap
(ekstraksi fakta internal → ringkasan inti), menghasilkan output JSON berisi field
fakta individual + `ringkasan_inti` (1-2 paragraf) + klasifikasi matra (4 kategori).

## 14. Hal yang Masih Perlu Dikoordinasikan

- Konfirmasi apakah proyek ini murni akademik atau juga diarahkan jadi tool
  operasional Pussiber (berdampak ke keputusan akses/auth lanjutan).
- Konfirmasi preferensi institusional soal negara/matra prioritas dari 10 negara
  yang diusulkan.
- Konfirmasi akses ke database Buku Putih Pertahanan negara-negara terkait.
- Validasi ketersediaan volume berita aktual untuk tiap negara pada rentang waktu
  Januari 2025 – Agustus 2026 sebelum finalisasi daftar 10 negara.
