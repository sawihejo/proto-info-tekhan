# Backend — FastAPI + PostgreSQL + Crawler

Backend penuh untuk dashboard: crawler multi-sumber (RSS, halaman artikel,
GDELT) untuk 11 negara x 3 matra (+ 3 kategori tambahan non-matra: siber,
lintas-matra, kebijakan-umum), pipeline pemrosesan yang
memanggil `AI/` untuk ringkasan dan klasifikasi, API publik read-only, API
admin (tambah/sunting/hapus/proses-ulang berita, kelola akun), login wajib
tiga peran, dan penjadwal harian.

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
`AI/.env`. Penyedianya **Ollama**, jadi fase `ai` butuh server Ollama hidup
di mesin yang sama, bukan API key. Lihat `AI/README.md`.

Port host sengaja 5433: mesin dev ini sudah punya PostgreSQL lokal di 5432,
dan Windows membiarkan dua proses bind ke port sama tanpa error sehingga
koneksi diam-diam nyasar ke server yang salah.

### Akun & peran (login wajib)

Sejak login wajib diterapkan, SELURUH endpoint (kecuali `/api/auth/login` dan
`/health`) mensyaratkan token, dan tiga peran dibedakan: **pengguna** (baca
saja), **pengelola** (tambah/sunting/proses ulang berita), **admin** (semua
itu, plus hapus permanen dan manajemen akun lewat `/api/akun`).

Kalau database ini sudah ada SEBELUM login wajib (kolom `users.role` masih
tanpa `aktif`/`dibuat_pada`/constraint), jalankan migrasi manual sekali:

```powershell
python -m app.migrasi_peran
```

Kalau database ini sudah ada SEBELUM keamanan sesi per peran (29 September
2026 — kolom `users.versi_token` dan tabel `percobaan_login` belum ada),
jalankan migrasi manual sekali:

```powershell
python -m app.migrasi_sesi
```

Kalau database ini sudah ada SEBELUM retensi data bertingkat (29 September
2026 — `berita.teks_mentah` masih NOT NULL dan kolom
`berita.teks_diarsipkan_pada` belum ada), jalankan migrasi manual sekali:

```powershell
python -m app.migrasi_retensi
```

Proyek ini tidak memakai Alembic — `Base.metadata.create_all` tidak
meng-ALTER tabel yang sudah ada, jadi kolom baru pada `users` butuh skrip ini.
Aman dijalankan berkali-kali.

Isi `JWT_SECRET` di `.env` dengan nilai acak, lalu buat akun:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"   # tempel ke .env
python -m app.seed_admin --username admin     --password "..." --role admin
python -m app.seed_admin --username pengelola --password "..." --role pengelola
python -m app.seed_admin --username pengguna  --password "..." --role pengguna
```

Backend **menolak jalan** kalau `JWT_SECRET` masih nilai contoh. Itu disengaja:
kunci penanda tangan yang bisa ditebak berarti token buatan siapa pun diterima,
dan tidak ada yang akan menyadarinya sampai sistem dipakai sungguhan.

Tidak ada endpoint registrasi mandiri — akun ADMIN PERTAMA hanya dibuat lewat
perintah di atas (brief bagian 9). Setelah itu, akun lain (peran apa pun) bisa
ditambah lewat halaman Kelola Akun frontend (`/admin/akun`, hanya admin) tanpa
akses terminal. Menjalankan `seed_admin.py` ulang atas username yang sama akan
mengganti password (dan perannya, dan mengaktifkannya kembali kalau sempat
dinonaktifkan) — itu sekaligus jalur reset password/pemulihan akses darurat.

## Menjalankan API

```powershell
uvicorn app.main:app --reload      # http://localhost:8000/docs
```

## Menjalankan crawler

```powershell
python jalankan_crawler.py ingest                    # RSS + halaman artikel -> filter -> DB
python jalankan_crawler.py ai                        # antrean -> pipeline AI -> DB
python jalankan_crawler.py status                    # ringkasan isi DB
python jalankan_crawler.py cakupan                   # validasi cakupan negara x matra (peran pelaku)
python jalankan_crawler.py uji-filter                # regresi kata kunci negara
python jalankan_crawler.py jadwal                    # penjadwal harian (proses terpisah, long-running)

python jalankan_crawler.py sinkron-negara [--terapkan]     # lengkapi relasi negara berita lama
python jalankan_crawler.py perbaiki-pelaku [--terapkan]    # koreksi ulang peran pelaku pasca-perbaikan filter

python jalankan_crawler.py gdelt --sumber api        # sapu kandidat lewat GDELT DOC API 2.0 (rentan batas laju)
python jalankan_crawler.py gdelt --sumber csv        # sapu kandidat lewat berkas GKG statis (tanpa batas laju)
python jalankan_crawler.py kandidat                  # lihat kandidat tersimpan (--negara, --status, --limit)

python jalankan_crawler.py laporan-mingguan          # buat laporan mingguan (default: minggu kalender lalu)
python jalankan_crawler.py reklasifikasi-lintas-matra # pilah "lintas-matra" lama (sekali, setelah migrasi taksonomi)
python jalankan_crawler.py review-kata-kunci --tulis lembar.csv    # buat lembar review manual kata kunci
python jalankan_crawler.py review-kata-kunci --hitung lembar.csv   # hitung presisi dari lembar yang sudah diisi
```

Dua fase sengaja dipisah: `ingest` deterministik dan cepat, `ai` lambat
(~60 detik/artikel) dan bisa terhenti karena gangguan server inferensi. Kalau
menyatu, batch yang terpotong di tengah akan membuang berita yang sudah
berhasil diambil.

**`uji-filter` wajib dijalankan setiap kali kata kunci negara diubah.** Ia
membandingkan hasil filter versi baru terhadap pemicu yang dibekukan di
`berita.catatan_filter` saat berita itu masuk, jadi regresi pada negara yang
sudah terverifikasi langsung ketahuan tanpa perlu jaringan maupun inferensi.

`gdelt` punya dua jalur: `--sumber api` (DOC API 2.0, sangat rentan batas
laju untuk sapuan rutin) dan `--sumber csv` (berkas GKG statis, tanpa
rate-limit sama sekali, tapi belum terhubung ke `scheduler.py` — masih
dijalankan manual). Baik hasil GDELT maupun promosi kandidat ke `berita`
selalu lewat tabel `kandidat_berita`, tidak pernah langsung — lihat catatan
di `app/models.py` untuk alasannya.

## Struktur

```
backend/
├── app/                  # FastAPI (API publik + endpoint admin)
│   ├── main.py           # entry point
│   ├── config.py         # env, DB URL
│   ├── database.py       # engine + session SQLAlchemy
│   ├── models.py         # ORM — persis skema brief bagian 7
│   ├── schemas.py        # Pydantic request/response API
│   ├── auth.py           # bcrypt + JWT, pengguna_saat_ini + butuh_peran(...)
│   ├── migrasi_peran.py  # migrasi manual kolom users (aktif, dibuat_pada, ck_users_role)
│   ├── migrasi_sesi.py   # migrasi manual users.versi_token + tabel percobaan_login
│   ├── migrasi_retensi.py  # migrasi manual teks_mentah nullable + teks_diarsipkan_pada
│   ├── seed_admin.py     # buat/ubah akun peran apa pun (CLI, bukan endpoint)
│   └── routers/
│       ├── berita.py     # login wajib (semua peran), read-only
│       ├── mingguan.py   # login wajib (semua peran), read-only
│       ├── auth.py       # POST /api/auth/login (terbuka), GET /api/auth/saya
│       ├── admin.py      # pengelola+admin: tambah/sunting/proses-ulang; admin saja: hapus
│       └── akun.py       # admin saja: kelola akun (/api/akun)
├── crawler/                    # deterministik, TANPA AI
│   ├── sumber_pilot.py         # 11 sumber, robots.txt diverifikasi manual
│   ├── fetcher_rss.py          # feedparser, jeda 3 detik antar-feed
│   ├── fetcher_artikel.py      # teks penuh dari halaman artikel (daftar putih domain)
│   ├── fetcher_gdelt.py        # GDELT DOC API 2.0, jeda 6 detik (batas laju keras)
│   ├── fetcher_gdelt_csv.py    # GDELT via berkas GKG statis, tanpa rate-limit
│   ├── kueri_gdelt.py          # katalog kueri per negara
│   ├── sapu_gdelt.py           # GDELT (API/CSV) -> tabel kandidat_berita
│   ├── filter_negara.py        # 11 negara, skema kata kunci 4 tingkat
│   ├── filter_topik.py         # penjaga topik untuk feed berita umum
│   ├── uji_filter.py           # regresi filter negara + topik atas data nyata
│   ├── review_kata_kunci.py    # lembar CSV review manual + penghitung presisi
│   ├── dedup.py                # hash(judul + tanggal_terbit)
│   ├── laporan_mingguan.py     # orkestrator laporan mingguan (panggil AI/summarizer)
│   ├── pipeline_harian.py      # orkestrator harian — SATU-SATUNYA titik sambung ke AI/
│   ├── retensi.py              # arsip bertingkat: kosongkan teks lama, buang kandidat/log basi
│   └── scheduler.py            # APScheduler + penjaga batas laju berbasis log_crawl
├── tests/                       # pytest, fungsi murni (filter, parser, fetcher, skema AI)
└── data/log/                    # log crawl (tidak ikut commit)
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

## Catatan skema

**Matra dan kategori tambahan dipisah sejak 24 September 2026** (doktrin
TNI: matra hanya berarti tiga angkatan). `klasifikasi.matra` (+`matra_ai`)
punya 3 nilai: `darat`, `laut`, `udara`, nullable. `klasifikasi.
kategori_tambahan` (+`kategori_tambahan_ai`) punya 3 nilai non-matra:
`siber`, `lintas-matra`, `kebijakan-umum`, juga nullable. CHECK constraint
`ck_klasifikasi_satu_klasifikasi` menjamin TEPAT SATU dari matra/
kategori_tambahan terisi per baris. AI/admin tetap membuat satu keputusan
dari enam nilai gabungan (`app/models.py::pisah_klasifikasi_operasi()`
yang memecahnya ke kolom yang tepat). Sebelumnya kolom `matra` tunggal
memuat kelima nilai sekaligus (termasuk siber/lintas-matra sebagai "matra"
keempat/kelima) — migrasi `python -m app.migrasi_kategori_tambahan` (lalu
`python jalankan_crawler.py reklasifikasi-lintas-matra` sekali) memisahkan
data lama. Pastikan kode baru (termasuk filter di frontend) mengakomodasi
dua kolom ini, bukan satu kolom lima nilai.

## Cakupan saat ini

- **Skema data**: `app/models.py` — 12 tabel + CHECK constraint di Postgres
  (`berita`, `ringkasan_berita`, `klasifikasi`, `kandidat_berita`,
  `laporan_mingguan`, `users` dengan 3 peran, dll).
- **Crawler**: `sumber_pilot.py` (11 sumber aktif, robots.txt diverifikasi
  manual, 12 kandidat lain ditolak atas dasar etika dan tercatat alasannya),
  `fetcher_rss.py` + `fetcher_artikel.py` (RSS dan teks penuh dari halaman,
  daftar putih domain), `fetcher_gdelt.py` + `fetcher_gdelt_csv.py` (dua
  jalur GDELT, lihat "Menjalankan crawler" di atas), `filter_negara.py` (11
  negara, kata kunci 4 tingkat) + `filter_topik.py` (penjaga topik untuk
  feed berita umum), `dedup.py`.
- **Pipeline**: `pipeline_harian.py` (`ingest()` + `proses_ai()` +
  `proses_satu()`, satu-satunya titik sambung ke `AI/`), `laporan_mingguan.py`
  (sintesis mingguan per matra + per kategori tambahan + roll-up),
  `reklasifikasi_lintas_matra.py` (pilah satu kali baris lama "lintas-matra"
  ke makna barunya), `scheduler.py` (penjadwal harian + tabel `log_crawl`
  sebagai penjaga rate-limit).
- **API**: router publik read-only (`berita.py`, `mingguan.py`), autentikasi
  JWT tiga peran (`auth.py`), router admin untuk tambah/sunting/hapus/
  proses-ulang (`admin.py`), router kelola akun khusus admin (`akun.py`).
  Lihat [`lainnya/ARSITEKTUR-SISTEM.md`](../lainnya/ARSITEKTUR-SISTEM.md)
  untuk daftar endpoint lengkap.
- **Pengujian**: `pytest` atas fungsi murni (filter negara/topik, parser
  RSS, fetcher artikel, dedup, skema AI, laporan mingguan), tanpa
  Docker/jaringan/Ollama. Jalankan dengan `pytest` dari folder `backend/`.

## Belum dikerjakan

1. **Evaluasi formal** (brief bagian 10): skor rubrik untuk konfigurasi Ollama
   masih kosong, dan alat penghitung confusion matrix belum ada — walaupun
   data pasangannya sudah terkumpul lewat `klasifikasi.matra_ai`/
   `klasifikasi.kategori_tambahan_ai`.
2. Kata kunci 6 negara yang ditambahkan belakangan belum melewati review
   manual 10 sampel per negara terhadap data nyata; baru lolos regresi dan
   kasus jebakan. Alat pembuat lembar dan penghitung presisi sudah ada
   (`review-kata-kunci --tulis/--hitung`).
3. Jalur GDELT CSV (`--sumber csv`) belum terhubung ke `scheduler.py`, masih
   dijalankan manual lewat CLI.
4. Promosi kandidat GDELT menjadi berita masih manual lewat panel admin —
   belum ada tombol khusus di antarmuka.

Riwayat lengkap proses pengembangannya (termasuk temuan dan bug yang sudah
diperbaiki) ada di [`lainnya/RIWAYAT-PROYEK.md`](../lainnya/RIWAYAT-PROYEK.md)
dan catatan siklus di `lainnya/CATATAN-SIKLUS-*.md`.
