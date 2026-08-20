# Backend — Iterasi 2 (Pipeline Data Inti)

Deliverable sesuai brief: **Backend FastAPI + PostgreSQL berjalan end-to-end**,
cakupan sengaja sempit dulu — **Prancis x matra udara, ~20-30 berita** — bukan
langsung 10 negara x 4 matra (itu Iterasi 4).

Folder ini terpisah dari `AI/` secara sengaja: `AI/` isinya logika yang butuh
penilaian (klasifikasi, ekstraksi, ringkasan — LLM), folder ini isinya logika
deterministik (ambil data, simpan, jadwalkan) + API. Lihat "Titik integrasi"
di bawah untuk bagaimana keduanya tersambung.

## Setup

```powershell
cd e:\proto_info_tekhan\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

docker compose up -d           # Postgres di host port 5433 (bukan 5432)
```

Konfigurasi AI (penyedia, host, model) tidak diisi di sini — dibaca dari
`AI/.env`. Sejak Agustus 2026 penyedianya **Ollama**, jadi fase `ai` butuh
server Ollama hidup, bukan API key. Lihat `AI/README.md`.

Port host sengaja 5433: mesin dev ini sudah punya PostgreSQL lokal di 5432,
dan Windows membiarkan dua proses bind ke port sama tanpa error sehingga
koneksi diam-diam nyasar ke server yang salah.

### Akun admin

Isi `JWT_SECRET` di `.env` dengan nilai acak, lalu buat akunnya:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"   # tempel ke .env
python -m app.seed_admin                                        # admin / pussiber2026
python -m app.seed_admin --username satrio --password "..."     # atau akun sendiri
```

Backend **menolak jalan** kalau `JWT_SECRET` masih nilai contoh. Itu disengaja:
kunci penanda tangan yang bisa ditebak berarti token buatan siapa pun diterima,
dan tidak ada yang akan menyadarinya sampai sistem dipakai sungguhan.

Tidak ada endpoint registrasi — akun hanya dibuat lewat perintah di atas
(brief bagian 9). Menjalankannya ulang atas username yang sama akan mengganti
passwordnya; itu sekaligus jalur reset password prototipe ini.

## Menjalankan API

```powershell
uvicorn app.main:app --reload      # http://localhost:8000/docs
```

## Menjalankan crawler

```powershell
python jalankan_crawler.py ingest              # RSS + halaman artikel -> filter -> DB
python jalankan_crawler.py ai                  # antrean -> pipeline AI -> DB
python jalankan_crawler.py status              # ringkasan isi DB
python jalankan_crawler.py uji-filter          # regresi kata kunci negara
python jalankan_crawler.py sinkron-negara      # lengkapi relasi negara berita lama
python jalankan_crawler.py gdelt               # sapu kandidat dari GDELT
python jalankan_crawler.py kandidat            # lihat kandidat tersimpan
python jalankan_crawler.py jadwal              # penjadwal harian (proses terpisah)
```

Dua fase sengaja dipisah: `ingest` deterministik dan cepat, `ai` lambat
(~60 detik/artikel) dan bisa terhenti karena gangguan server inferensi. Kalau
menyatu, batch yang terpotong di tengah akan membuang berita yang sudah
berhasil diambil.

**`uji-filter` wajib dijalankan setiap kali kata kunci negara diubah.** Ia
membandingkan hasil filter versi baru terhadap pemicu yang dibekukan di
`berita.catatan_filter` saat berita itu masuk, jadi regresi pada negara yang
sudah terverifikasi langsung ketahuan tanpa perlu jaringan maupun inferensi.

## Struktur

```
backend/
├── app/                  # FastAPI (API publik + endpoint admin)
│   ├── main.py           # entry point
│   ├── config.py         # env, DB URL
│   ├── database.py       # engine + session SQLAlchemy
│   ├── models.py         # ORM — persis skema brief bagian 7
│   ├── schemas.py        # Pydantic request/response API
│   ├── auth.py           # bcrypt + JWT, dependency admin_saat_ini
│   ├── seed_admin.py     # buat/ubah akun admin (CLI, bukan endpoint)
│   └── routers/
│       ├── berita.py     # publik, read-only
│       ├── auth.py       # POST /api/auth/login
│       └── admin.py      # tulis: tambah/sunting/hapus/proses-ulang
├── crawler/               # deterministik, TANPA AI
│   ├── sumber_pilot.py    # 5 sumber, robots.txt diverifikasi manual
│   ├── fetcher_rss.py     # feedparser, jeda 3 detik antar-feed
│   ├── fetcher_artikel.py # teks penuh dari halaman artikel (daftar putih domain)
│   ├── fetcher_gdelt.py   # GDELT DOC API 2.0, jeda 6 detik (batas laju keras)
│   ├── kueri_gdelt.py     # katalog kueri per negara
│   ├── sapu_gdelt.py      # GDELT -> tabel kandidat_berita
│   ├── filter_negara.py   # 11 negara, skema kata kunci 4 tingkat
│   ├── uji_filter.py      # regresi filter terhadap data nyata
│   ├── dedup.py           # hash(judul + tanggal_terbit)
│   ├── pipeline_harian.py # orkestrator — SATU-SATUNYA titik sambung ke AI/
│   └── scheduler.py       # APScheduler + penjaga batas laju berbasis log_crawl
└── data/log/               # log crawl (tidak ikut commit)
```

## Titik integrasi dengan `AI/`

`AI/summarizer` dipanggil langsung sebagai modul Python dari
`crawler/pipeline_harian.py` (lewat `sys.path`, karena `AI/` bukan package
pip terpisah). Ini sengaja dibuat sesempit satu file, mengikuti pola yang
sama dengan `AI/summarizer/pipeline.py` (`_minta_json` sebagai satu-satunya
titik sentuh ke provider LLM) — kalau nanti backend/AI dipisah jadi service
berbeda (mis. AI jadi microservice sendiri), yang perlu diubah cuma file itu.

Output `HasilAnalisis` dari AI/ dipetakan 1:1 ke tabel `RingkasanBerita` +
`Klasifikasi` — field-nya memang dirancang sama persis dari awal, lihat
catatan di `app/models.py`.

## Kendala dari Iterasi 1 (sebagian sudah tidak berlaku)

- **Kuota Gemini free-tier**: `gemini-3.6-flash` terbukti kena limit 20
  request/hari (lihat `AI/README.md`), setara ~10 artikel/hari (2 panggilan
  per artikel). Target 20-30 berita untuk pilot Iterasi 2 ini **butuh 2-3
  hari** untuk diproses habis di tier gratis, atau kita perlu batching lintas
  hari di `scheduler.py`. Jangan asumsikan bisa proses 30 berita dalam satu
  run.
- **Skema matra sekarang punya nilai ke-5**: `"lintas-matra"` (ditambahkan
  setelah checkpoint evaluasi menemukan model memaksakan salah satu dari 4
  matra untuk berita yang sebenarnya lintas-domain/kebijakan umum). Pastikan
  `models.py` dan filter matra di frontend nanti mengakomodasi nilai ini,
  bukan cuma 4 kategori seperti tertulis di brief awal.

## Status pengerjaan

Sudah jalan & teruji (lihat `CATATAN-ITERASI-2.md` untuk bukti pengujian):

- ✅ `app/database.py`, `app/models.py` — 9 tabel + CHECK constraint di Postgres
- ✅ `crawler/sumber_pilot.py` — 5 sumber terverifikasi robots.txt
- ✅ `crawler/fetcher_rss.py`, `filter_negara.py`, `dedup.py`
- ✅ `crawler/pipeline_harian.py` — `ingest()` + `proses_ai()` + `proses_satu()`
- ✅ `app/routers/berita.py` + `app/main.py` — 5 endpoint publik read-only
- ✅ `app/auth.py` + `routers/auth.py` + `routers/admin.py` — login JWT dan
  6 endpoint tulis untuk panel admin, diuji ujung-ke-ujung lewat peramban

Ditambahkan pada Iterasi 4:

- ✅ `crawler/fetcher_artikel.py` — teks penuh dari halaman artikel. Ini yang
  menghidupkan Breaking Defense, Opex360, dan Defence Blog; sumber aktif naik
  dari 2 menjadi 5. Pengujian 10 kandidat feed menemukan **nol** yang memuat
  teks penuh, jadi kemampuan ini ternyata bukan pelengkap melainkan syarat
  untuk semua perluasan sumber.
- ✅ Kata kunci untuk 6 negara sisa (RUS, IND, QAT, ITA, CHN, AUS) beserta
  tingkat `kecuali` untuk frasa geografis ("South China Sea", "Indian Ocean")
  dan `crawler/uji_filter.py` sebagai regresinya.
- ✅ `crawler/fetcher_gdelt.py` + `sapu_gdelt.py` + tabel `kandidat_berita`.
- ✅ `crawler/scheduler.py` + tabel `log_crawl`.

Belum dikerjakan:

1. **Evaluasi formal** (brief bagian 10): skor rubrik untuk konfigurasi Ollama
   masih kosong, dan alat penghitung confusion matrix belum ada — walaupun
   data pasangannya sudah terkumpul lewat `klasifikasi.matra_ai`.
2. Kata kunci 6 negara baru belum melewati review manual 10 sampel per negara
   terhadap data nyata; baru lolos regresi dan kasus jebakan.
3. Promosi kandidat GDELT menjadi berita masih manual lewat panel admin —
   belum ada tombol khusus di antarmuka.
4. Belum ada test suite otomatis di mana pun dalam repo ini.
