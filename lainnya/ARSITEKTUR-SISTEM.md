# Arsitektur Sistem — Dashboard Berita Teknologi Pertahanan

> Disusun 15 September 2026 dari pembacaan langsung kode (`AI/`, `backend/`,
> `frontend/`), skema database (`backend/app/models.py`), daftar endpoint
> (`backend/app/routers/`), rute frontend (`frontend/src/app/`), serta
> dokumen historis proyek (`PRODUCT.md`, `lainnya/RIWAYAT-PROYEK.md`,
> README tiap sub-folder). Tujuannya sebagai satu titik rujukan arsitektur
> yang lebih ringkas dari `RIWAYAT-PROYEK.md` (kronologi) tapi lebih
> lengkap dari README tiap folder (yang menurut `RIWAYAT-PROYEK.md` §5
> sudah usang di beberapa bagian).
>
> Sumber kebenaran kalau ada konflik: kode > `PRODUCT.md` > `RIWAYAT-PROYEK.md`
> > README sub-folder.

---

## 1. Ringkasan Satu Paragraf

Sistem ini mengumpulkan berita teknologi pertahanan dari 11 negara (Indonesia
+ 10 mitra kerja sama militer), memfilternya lewat aturan deterministik
(negara + topik + robots.txt), meringkas dan mengklasifikasikannya dengan
LLM lokal (Ollama), menyimpannya di PostgreSQL, lalu menampilkannya lewat
dashboard Next.js (peta 2D, filter, panel admin) dengan akses berbasis peran
(login wajib, tiga peran). Statusnya proyek On the Job Training (OJT) dengan
potensi menjadi tool internal Pussiber (belum diputuskan).

---

## 2. Tiga Track & Kenapa Dipisah

```
┌─────────────┐      panggilan modul Python       ┌─────────────┐      HTTP/JSON      ┌──────────────┐
│    AI/      │ <───────────────────────────────  │  backend/   │ ──────────────────> │  frontend/   │
│ (penilaian  │   lewat pipeline_harian.py         │ (deterministik│                    │ (Next.js 16, │
│  LLM)       │   & laporan_mingguan.py            │  + API +    │                    │  React 19)   │
└─────────────┘                                    │  crawler)   │                    └──────────────┘
                                                     └──────┬──────┘
                                                            │ SQLAlchemy
                                                            ▼
                                                     ┌─────────────┐
                                                     │ PostgreSQL  │
                                                     │ (Docker,    │
                                                     │  port 5433) │
                                                     └─────────────┘
```

Pemisahan disengaja sepanjang riwayat proyek:

- **`AI/`** — logika yang butuh *penilaian* (LLM): relevansi, klasifikasi
  matra, ekstraksi fakta 5W1H internal, sintesis `ringkasan_inti` naratif,
  dan (tambahan) sintesis laporan mingguan per matra. Tidak tahu apa pun
  soal database atau HTTP — hanya menerima teks, mengembalikan JSON tervalidasi
  Pydantic.
- **`backend/`** — logika deterministik: crawler (RSS/GDELT/halaman artikel),
  filter negara & topik, dedup, penyimpanan, API publik, autentikasi &
  otorisasi peran, penjadwal harian.
- **`frontend/`** — presentasi: peta dunia, filter, daftar berita, chart,
  panel admin, login.

Titik sambung AI↔backend sengaja disempitkan jadi **satu file**
(`backend/crawler/pipeline_harian.py`, memanggil `AI/summarizer` lewat
`sys.path` karena `AI/` bukan package pip terpisah) — kalau nanti AI
dipisah jadi microservice sendiri, yang perlu diubah cuma titik itu.

---

## 3. Alur Data End-to-End

```
Sumber luar (RSS / halaman artikel / GDELT)
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ INGEST (backend/crawler/, deterministik, cepat)            │
│  1. fetcher_rss.py / fetcher_artikel.py / fetcher_gdelt.py  │
│  2. filter_topik.py   — buang berita non-pertahanan         │
│  3. filter_negara.py  — cocokkan 11 negara, tandai pelaku/   │
│                          terlibat, catat pemicu kata kunci   │
│  4. dedup.py           — hash(judul + tanggal_terbit)        │
│  → simpan baris `berita` (status_ai='menunggu')              │
│    ATAU baris `kandidat_berita` (GDELT, tanpa teks penuh)    │
└───────────────────────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ PROSES AI (backend/crawler/pipeline_harian.py→AI/summarizer,│
│ lambat, ~63 detik/artikel, terpisah dari ingest agar batch   │
│ yang terhenti tidak membuang hasil ingest yang sudah didapat)│
│  Tahap 0  qwen3:4b → relevan? + matra + confidence           │
│  Tahap 1  qwen3:8b → fakta 5W1H (internal, tidak ditampilkan)│
│  Tahap 2  qwen3:8b → ringkasan_inti + entitas_alutsista       │
│  → simpan `ringkasan_berita` + `klasifikasi` + relasi entitas │
│  → status_ai: 'selesai' | 'gagal' | 'dilewati' (tidak relevan)│
└───────────────────────────────────────────────────────────┘
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ API (backend/app/, FastAPI, login wajib)                     │
│  Endpoint publik (semua peran): berita, negara, sumber,       │
│  statistik, meta, laporan mingguan                            │
│  Endpoint admin (pengelola/admin): tambah/sunting/proses-ulang│
│  Endpoint akun (admin saja): kelola pengguna                  │
└───────────────────────────────────────────────────────────┘
        │  HTTP/JSON (cookie httpOnly diteruskan sebagai header
        │  Authorization lewat route handler Next.js)
        ▼
┌───────────────────────────────────────────────────────────┐
│ FRONTEND (Next.js 16 App Router, React 19)                   │
│  /            Monitoring — panel mingguan + tren               │
│  /peta-berita Peta dunia 2D + filter + daftar + chart          │
│  /tentang-data Transparansi sumber & kepatuhan etika            │
│  /admin, /admin/akun  Panel kelola berita & akun                │
│  /masuk        Login semua peran                                │
└───────────────────────────────────────────────────────────┘
```

Jalur alternatif GDELT (CSV/GKG, lihat §7) masuk lewat `kandidat_berita`
terlebih dulu — bukan langsung ke `berita` — karena GDELT tidak pernah
memberi teks artikel penuh, hanya metadata + URL. Baris kandidat naik jadi
`berita` hanya setelah teksnya benar-benar didapat (otomatis via
`fetcher_artikel.py` untuk domain terverifikasi, atau ditempel manual admin).

---

## 4. Skema Database (PostgreSQL, via SQLAlchemy ORM)

| Tabel | Fungsi | Catatan penting |
|---|---|---|
| `users` | Akun & peran | 3 peran: `pengguna` (baca), `pengelola` (kelola berita), `admin` (+hapus permanen & kelola akun). Dinonaktifkan (`aktif=false`), bukan dihapus — menjaga jejak `ditambahkan_oleh`/`dikoreksi_oleh`. |
| `negara` | 11 negara acuan | Koordinat lat/lng + `konteks` (kurasi manusia, bukan AI) untuk hover peta. |
| `sumber` | Sumber berita terdaftar | `tier_kredibilitas` (Resmi/Spesialis Pertahanan/Media Umum), jejak kepatuhan `robots_dicek_pada` + `catatan_kepatuhan` — diisi manual, disengaja (keputusan etika bukan simpulan skrip). |
| `berita` | Satu baris = satu artikel dengan teks penuh (invarian dijaga ketat) | `status_ai` (menunggu/selesai/gagal/dilewati), `asal_input` (crawler/admin_input), `hash_dedup`, `catatan_filter` (jejak kenapa lolos filter negara, terpisah dari `catatan_status` AI). |
| `berita_negara` | Relasi N:M berita↔negara | `role`: `pelaku` atau `terlibat`. |
| `ringkasan_berita` | Hasil AI 1:1 dengan berita | Kolom 5W1H internal (tidak ditampilkan user) + `ringkasan_inti` (yang tampil) + `model_versi`. |
| `klasifikasi` | Hasil klasifikasi AI 1:1 dengan berita | `matra` (label final, bisa dikoreksi admin) **terpisah** dari `matra_ai` (prediksi asli AI, tidak pernah ditimpa) — supaya confusion matrix evaluasi tetap bisa dihitung setelah koreksi manusia. `relevan` + `alasan_klasifikasi` menyimpan berita yang DITOLAK filter (diaudit, bukan dibuang diam-diam). |
| `entitas_alutsista` + `berita_entitas` | Nama sistem senjata yang disebut AI, relasi N:M ke berita | |
| `kandidat_berita` | Petunjuk dari GDELT: judul+URL, TANPA teks | Tabel terpisah dari `berita` secara sengaja (lihat docstring `models.py`) — mencegah pelanggaran invarian "satu baris = teks lengkap ada", dan mencegah `/api/meta` melaporkan angka yang menyesatkan. |
| `log_crawl` | Jejak tiap eksekusi job terjadwal | Dobel fungsi: penjaga rate-limit 1x/hari (dicek dari tabel, bukan dari jadwal cron) + bukti kepatuhan (kapan sistem menyentuh sumber luar). |
| `laporan_mingguan` | Satu baris per minggu (Senin-Minggu) | `per_matra` (JSON): ringkasan+saran AI per matra (hingga 5 panggilan LLM terpisah) di-roll-up jadi satu ringkasan keseluruhan — menaikkan cakupan efektif sintesis dari ~21% jadi ~87% berita/minggu dibanding pendekatan sampel lama. |

**5 nilai matra** (bukan 4 seperti rencana awal brief): `darat`, `laut`,
`udara`, `siber`, `lintas-matra` (ditambahkan setelah model memaksakan satu
matra untuk berita yang sebenarnya lintas-domain).

**5 nilai bentuk kerja sama**: `latihan-bersama`, `pengadaan-alutsista`,
`perjanjian-pertahanan`, `pengembangan-domestik`, `lainnya`.

---

## 5. Modul AI (`AI/summarizer/`)

| File | Fungsi |
|---|---|
| `config.py` | Pilihan penyedia (Ollama/Gemini) & model, host, path |
| `penyedia.py` | Satu-satunya titik sentuh SDK/HTTP penyedia LLM |
| `schema.py` | Skema output Pydantic — bentuknya mengikuti tabel DB |
| `prompts.py` | Semua teks prompt |
| `pipeline.py` | Urutan tahap; tidak tahu penyedia mana yang aktif |
| `validasi.py` | Pemeriksaan kewarasan output + deteksi entitas karangan |
| `laporan_mingguan.py` | Sintesis ringkasan mingguan per matra + roll-up |

**Alur 3 tahap per artikel:**

```
teks artikel
   ├─ Tahap 0 (qwen3:4b, think=False)  relevan? + matra + confidence
   ├─ Tahap 1 (qwen3:8b)               fakta 5W1H            [internal]
   └─ Tahap 2 (qwen3:8b)               ringkasan_inti + entitas_alutsista [ke user]
```

**Penyedia: Ollama lokal** (pivot dari Claude API → Gemini → Ollama).
Alasan final: kuota Gemini free tier (~10 artikel/hari, RPD 20) tidak cukup
untuk crawler harian; Ollama tidak butuh API key/kuota — yang membatasi
hanya waktu inferensi (~63 detik/artikel model 8B). Pertimbangan tambahan:
kedaulatan data — teks berita tidak pernah keluar dari mesin yang
menjalankannya, relevan untuk sistem OSINT pertahanan.

**Temuan teknis yang membentuk desain** (bukan asumsi, diukur langsung):
1. Mode `think=True` pada Qwen3 memperlambat 13x tanpa menaikkan kualitas
   klasifikasi, dan justru merusak ekstraksi fakta (bahasa Inggris bocor,
   tanggal salah tempat) → `think=False` dipakai.
2. Structured output (Pydantic) menjamin bentuk, bukan isi — perlu lapisan
   `validasi.py` terpisah untuk memastikan isi juga benar.
3. Contoh dalam prompt bisa disalin mentah oleh model kecil (nama alutsista
   contoh keluar sebagai jawaban karangan) — prompt hanya meminta,
   pemeriksaan yang membuktikan.

---

## 6. Backend (`backend/`)

### 6.1 Struktur

```
backend/
├── app/                    # FastAPI
│   ├── main.py             # entry point, CORS, health check
│   ├── config.py           # env, DB URL
│   ├── database.py         # engine + session SQLAlchemy
│   ├── models.py           # ORM (lihat §4)
│   ├── schemas.py          # Pydantic request/response API
│   ├── auth.py             # bcrypt + JWT, pengguna_saat_ini() + butuh_peran(...)
│   ├── migrasi_peran.py    # migrasi manual kolom users (tidak pakai Alembic)
│   ├── seed_admin.py       # buat/ubah akun via CLI (bukan endpoint)
│   └── routers/
│       ├── berita.py       # publik, read-only, semua peran login
│       ├── mingguan.py     # publik, read-only, semua peran login
│       ├── auth.py         # POST /api/auth/login (terbuka), GET /api/auth/saya
│       ├── admin.py        # pengelola+admin: tambah/sunting/proses-ulang; admin saja: hapus
│       └── akun.py         # admin saja: kelola akun
├── crawler/                 # deterministik, TANPA AI
│   ├── sumber_pilot.py      # 11 sumber terverifikasi robots.txt
│   ├── fetcher_rss.py       # feedparser
│   ├── fetcher_artikel.py   # teks penuh dari halaman (whitelist domain)
│   ├── fetcher_gdelt.py     # GDELT DOC API 2.0
│   ├── kueri_gdelt.py       # katalog kueri per negara
│   ├── sapu_gdelt.py        # GDELT → kandidat_berita
│   ├── filter_negara.py     # 11 negara, kata kunci 4 tingkat + level "kecuali"
│   ├── filter_topik.py      # penjaga topik untuk feed berita umum
│   ├── uji_filter.py        # regresi filter atas data nyata (wajib jalan tiap ubah kata kunci)
│   ├── dedup.py              # hash(judul+tanggal_terbit)
│   ├── pipeline_harian.py    # orkestrator — SATU-SATUNYA titik sambung ke AI/
│   └── scheduler.py          # APScheduler + penjaga rate-limit berbasis log_crawl
└── tests/                     # pytest, 57 tes (per RIWAYAT-PROYEK.md 7 Sep 2026)
```

### 6.2 Endpoint API (semua di bawah `/api` kecuali `/health`)

| Method | Path | Akses | Fungsi |
|---|---|---|---|
| GET | `/health` | terbuka | cek hidup |
| POST | `/api/auth/login` | terbuka | login, dapat JWT |
| GET | `/api/auth/saya` | login | info akun sendiri |
| GET | `/api/negara` | login | daftar negara |
| GET | `/api/sumber` | login | daftar sumber + kepatuhan |
| GET | `/api/berita` | login | daftar berita (ringkas, filterable) |
| GET | `/api/berita/{id}` | login | detail satu berita |
| GET | `/api/statistik` | login | agregat untuk chart |
| GET | `/api/meta` | login | metadata (total berita, rentang tanggal, dst.) |
| GET | `/api/mingguan/terbaru` | login | laporan mingguan terbaru |
| GET | `/api/mingguan/riwayat` | login | daftar laporan mingguan lampau |
| GET | `/api/mingguan/tren` | login | tren mingguan |
| GET | `/api/mingguan/tren-negara` | login | tren per negara |
| GET | `/api/mingguan/{periode_mulai}` | login | laporan mingguan spesifik |
| POST | `/api/admin/berita` | pengelola/admin | tambah berita manual |
| GET | `/api/admin/berita/{id}/status` | pengelola/admin | status proses AI |
| PATCH | `/api/admin/berita/{id}` | pengelola/admin | sunting berita (termasuk koreksi matra) |
| DELETE | `/api/admin/berita/{id}` | admin saja | hapus permanen |
| GET | `/api/admin/antrean` | pengelola/admin | antrean status_ai='menunggu' |
| POST | `/api/admin/berita/{id}/proses-ulang` | pengelola/admin | jalankan ulang AI |
| GET/POST/PATCH | `/api/akun` | admin saja | kelola akun (list/tambah/ubah peran/nonaktifkan) |

Login wajib untuk **seluruh** endpoint kecuali `/api/auth/login` dan
`/health` — ditegakkan sampai lapisan API, bukan hanya gerbang tampilan
(dibuktikan lewat `curl` tanpa token → 401).

### 6.3 CLI crawler (`jalankan_crawler.py`)

```
ingest              # RSS + halaman artikel → filter → DB
ai                  # antrean → pipeline AI → DB
status              # ringkasan isi DB
uji-filter          # regresi kata kunci negara
sinkron-negara      # lengkapi relasi negara berita lama
gdelt               # sapu kandidat dari GDELT DOC API
kandidat            # lihat kandidat tersimpan
jadwal              # penjadwal harian (proses terpisah, long-running)
```

`ingest` dan `ai` sengaja dipisah (cepat+deterministik vs
lambat+bisa-gagal) agar batch yang terhenti tidak membuang hasil ingest
yang sudah berhasil.

---

## 7. Sumber Data & Kepatuhan Etika

**11 sumber terdaftar aktif**, **12 kandidat sumber ditolak** atas dasar
etika (per PRD 7 Sep 2026). Aturan yang dipegang konsisten:

- Sumber yang `robots.txt`-nya memblokir semua bot (`Disallow: /`, mis.
  Janes) → ditolak total.
- Sumber yang robots.txt-nya mengizinkan `User-agent: *` tapi memblokir
  nama-nama bot AI eksplisit (termasuk `claudebot`) → **tetap ditolak**
  (contoh: The Diplomat, IDRW), walau crawler ini bukan bot bernama persis
  itu — karena fungsinya sama (mengambil teks untuk diberi ke model bahasa).
  Preseden ini disebut "Kelompok B" dalam catatan proyek.
- Keputusan robots.txt diisi **manual** oleh manusia di kolom
  `sumber.robots_dicek_pada` + `catatan_kepatuhan`, bukan disimpulkan
  otomatis oleh skrip — dan ditampilkan terbuka di halaman `/tentang-data`,
  bukan disimpan sebagai catatan internal.
- Dampak nyata: 3 dari 4 media Indonesia yang diperiksa (Antara, Tempo,
  Republika) memblokir claudebot → liputan Indonesia atas pertahanannya
  sendiri hampir seluruhnya tertutup untuk crawler otomatis (Indonesia
  masih 0 berita sebagai pelaku per data terakhir yang tercatat).

**Tiga jalur pengambilan data:**
1. **RSS** (`fetcher_rss.py`) — cepat tapi kebanyakan feed hanya memberi
   ringkasan pendek, bukan teks penuh (10 feed diuji, 0 yang penuh di luar
   2 pengecualian awal).
2. **Halaman artikel** (`fetcher_artikel.py`) — whitelist domain, mengambil
   teks penuh langsung dari halaman. Ini yang menghidupkan mayoritas sumber
   aktif — ternyata syarat, bukan pelengkap.
3. **GDELT** (`fetcher_gdelt.py` DOC API, dan jalur CSV/GKG di
   `PANDUAN-CSV-GDELT.md`) — hanya metadata+URL, tidak pernah teks penuh.
   DOC API terhambat rate-limit ketat (1 req/5 detik, cepat kena 429).
   Jalur CSV/GKG (GKG terbit tiap 15 menit) terbukti jauh lebih produktif
   (40 kandidat dari 4 berkas GKG vs 1 kandidat dari DOC API di hari yang
   sama) tapi **masih manual lewat CLI**, belum terhubung ke
   `scheduler.py`. Tema bawaan GKG (MILITARY dll.) tidak dipakai untuk
   menyeleksi (presisi ~10% saja) — GKG hanya "penemu URL", seleksi tetap
   pakai `filter_negara.py`+`filter_topik.py` proyek sendiri (~80% presisi).

**Input manual admin** adalah jalur resmi (bukan cadangan) untuk sumber
yang tidak boleh di-crawl otomatis (Janes, The Diplomat, IDRW, mayoritas
media Indonesia) — inilah satu-satunya jalan masuk data dari sumber itu.

---

## 8. Frontend (`frontend/`)

Next.js 16 (App Router) + React 19 + Tailwind 4, tanpa library komponen UI
eksternal (semua neumorphic buatan sendiri).

### 8.1 Rute

| Rute | Isi | Akses |
|---|---|---|
| `/masuk` | Login (semua peran) | terbuka |
| `/` | Monitoring: panel ringkasan mingguan AI + tren | login |
| `/peta-berita` | Peta dunia 2D (proyeksi Equal Earth via `d3-geo`+`topojson-client`) + filter + daftar berita + chart | login |
| `/tentang-data` | Halaman transparansi: daftar sumber + status kepatuhan etika, diambil langsung dari DB | login |
| `/admin` | Panel kelola berita (tambah/sunting/proses ulang) | pengelola, admin |
| `/admin/akun` | Kelola akun (tambah, ubah peran, nonaktifkan, reset sandi) | admin saja |

Dashboard sebelumnya satu halaman padat dengan globe 3D — dipecah jadi 3
halaman dan globe 3D diganti peta 2D SVG menyusul keluhan pembimbing
(terasa lambat/berat, globe beranimasi terus walau tak terlihat, ~1,8 MB
JS WebGL yang tidak perlu, dashboard terlalu padat, font terlalu kecil).
Hasil: JS statis turun dari 3,1 MB → 1,3 MB (-58%).

### 8.2 Autentikasi frontend

- Token JWT disimpan sebagai **cookie httpOnly** (bukan `localStorage`),
  diset lewat route handler Next.js `src/app/api/sesi/route.ts`.
- Pemanggilan API dari Client Component diteruskan lewat
  `src/app/api/teruskan/[...jalur]/route.ts` (proxy terautentikasi) —
  JavaScript di browser tidak pernah menyentuh token.
- `src/proxy.ts` (Next.js 16 mengganti `middleware.ts` → `proxy.ts`) adalah
  gerbang cepat yang hanya memeriksa keberadaan cookie sesi — **bukan**
  batas keamanan sesungguhnya (itu ada di backend, ditegakkan sampai
  lapisan API per §6.2).
- Konsekuensi teknis diterima sadar: 5 rute yang sebelumnya bisa statis
  (hasil optimasi performa 1 September) jadi dinamis karena membaca cookie.

### 8.3 Struktur

```
src/
├── app/
│   ├── layout.tsx       # ambil data server-side, sediakan tema + provider data
│   ├── page.tsx          # Monitoring
│   ├── peta-berita/      # Peta + filter + daftar + chart
│   ├── tentang-data/     # Transparansi
│   ├── admin/            # Panel kelola berita + akun
│   └── masuk/            # Login
├── components/           # PetaDunia, NewsList, NewsDetail, Charts, FilterBar, ui, dll.
└── lib/
    ├── api.ts             # klien backend Server Component (cache 5 menit)
    ├── api-admin.ts       # klien bertoken untuk panel admin (tanpa cache)
    ├── api-client.ts      # terpisah dari api.ts agar next/headers tidak ikut bundle ke Client Component
    ├── sesi-server.ts     # satu-satunya tempat cookie sesi dibaca
    ├── mock-data.ts       # BUKAN dummy — label tampilan + 11 negara + id poligon peta + rentang tanggal acuan
    ├── theme.tsx          # terang/gelap/sistem, tanpa kedipan saat muat
    └── types.ts           # tipe domain, mengikuti nilai backend apa adanya
```

Aturan wajib (ditegakkan lint `--max-warnings=0`): pengambilan data di
Server Component (bukan `useEffect`+`setState`), dan render harus murni
(`Date.now()` di badan render ditolak — waktu diformat sekali lalu
disimpan sebagai teks).

---

## 9. Autentikasi & Otorisasi (Ringkas)

| Peran | Baca dashboard | Tambah/sunting/proses ulang berita | Hapus permanen | Kelola akun |
|---|---|---|---|---|
| `pengguna` | ✅ | ❌ | ❌ | ❌ |
| `pengelola` | ✅ | ✅ | ❌ | ❌ |
| `admin` | ✅ | ✅ | ✅ | ✅ |

- Login wajib untuk seluruh dashboard (bukan hanya panel admin seperti
  versi sebelumnya).
- Tidak ada registrasi mandiri — akun admin pertama hanya lewat CLI
  `python -m app.seed_admin`; akun berikutnya (peran apa pun) ditambah
  lewat `/admin/akun` (khusus admin).
- Tidak ada halaman "lupa kata sandi" — reset dilakukan admin
  (`seed_admin.py` ulang, atau lewat `/admin/akun`).
- Tidak ada tabel log aktivitas/audit trail untuk aksi pengguna (sengaja
  belum dikerjakan).

---

## 10. Input, Output & Hasil yang Diharapkan

### Input sistem
- **Otomatis**: RSS feed, halaman artikel (scrape), GDELT (DOC API / CSV
  GKG) — dari 11 sumber terdaftar, 1x per hari (dijaga `log_crawl`, bukan
  oleh jadwal cron-nya).
- **Manual**: form input berita oleh admin/pengelola (`/admin`) — jalur
  resmi untuk sumber yang robots.txt-nya menolak crawler.
- **Konfigurasi**: kata kunci negara (`filter_negara.py`), daftar sumber
  (`sumber_pilot.py`), env (`.env` di tiap sub-proyek).

### Output sistem
- **Ke pengguna dashboard**: daftar berita terfilter (negara, matra, bentuk
  kerja sama, rentang tanggal), ringkasan naratif per berita, peta sebaran
  negara, chart statistik, laporan mingguan AI (ringkasan + saran per
  matra + roll-up keseluruhan), halaman transparansi sumber.
- **Ke admin/pengelola**: antrean status pemrosesan AI, form
  tambah/sunting/hapus/proses-ulang berita, kelola akun.
- **Data yang TIDAK ditampilkan ke user biasa**: fakta 5W1H internal
  (dipakai untuk evaluasi & filtering, bukan tampilan), `matra_ai` mentah
  (hanya `matra` final yang tampil, kecuali di konteks evaluasi/audit).

### Hasil yang diharapkan (dari `PRODUCT.md`)
- **Jangka pendek** (persona utama: pembimbing lapangan/tim evaluasi OJT):
  bisa memahami sebaran dan isi data tanpa penjelasan lisan, dan bisa
  memverifikasi datanya nyata (bukan dummy/karangan).
- **Jangka panjang** (persona dituju, belum aktif: analis Pussiber):
  bisa memantau perkembangan teknologi pertahanan mitra tanpa membaca
  setiap artikel utuh — mengandalkan ringkasan AI + laporan mingguan.
- **Belum tercapai** (jujur dilaporkan, bukan ditutupi — prinsip produk
  "kejujuran data mengalahkan kesan lengkap"):
  1. Evaluasi formal (rubrik skor ringkasan, precision/recall klasifikasi,
     confusion matrix matra) — direncanakan brief §10, belum dijalankan.
  2. Rentang data penuh Januari 2025 (terhambat rate-limit GDELT).
  3. Indonesia sebagai pelaku masih 0 berita (terhambat blokir robots.txt
     media nasional).
  4. Status akademik-murni vs alat operasional Pussiber (brief §14) belum
     diputuskan — jawabannya akan mengubah kebutuhan akses, multi-pengguna,
     dan keamanan ke depan.

---

## 11. Prinsip Desain yang Mengikat Keputusan Teknis

Diringkas dari `PRODUCT.md` karena berulang kali membentuk keputusan
arsitektur di atas:

1. **Kejujuran data mengalahkan kesan lengkap** — sumber nol-berita tetap
   tampil apa adanya (lihat §7, §10).
2. **Keputusan etis ditampilkan, bukan disimpan diam-diam** — kolom
   kepatuhan `sumber` tampil di `/tentang-data`, bukan catatan internal.
3. **Satu baris berita berarti teks penuhnya ada** — alasan `kandidat_berita`
   dipisah total dari `berita` (§4, §3).
4. **Koreksi manusia tidak boleh menghapus jejak proses otomatis** — alasan
   `matra` vs `matra_ai` dipisah (§4).
5. **Meyakinkan saat demo tanpa mengorbankan pemakaian berulang** —
   menyeimbangkan kebutuhan persona utama (sekali lihat) vs persona dituju
   (pemakaian rutin).

---

## 12. Batasan Teknis & Isu Terbuka Saat Ini

- Pemrosesan AI menuntut **Ollama hidup di mesin yang sama** — tidak ada
  API key/kuota, yang membatasi adalah waktu (~63 detik/artikel model 8B).
- Belum ada Alembic — perubahan skema kolom pada tabel yang sudah ada
  butuh skrip migrasi manual (`migrasi_peran.py` sebagai contoh polanya).
- Jalur GDELT CSV/GKG (lebih produktif dari DOC API) masih manual lewat
  CLI, belum terhubung ke `scheduler.py`.
- Duplikat sindikasi ~32% pada jalur GDELT CSV, dan liputan Rusia condong
  ke berita perang umum alih-alih teknologi pertahanan spesifik — dua
  temuan yang diukur tapi belum diperbaiki.
- Tidak ada CDN/deployment production yang terdokumentasi di titik ini —
  seluruh setup yang tercatat adalah untuk pengembangan lokal
  (`docker compose up -d` untuk Postgres, `uvicorn --reload`, `next dev`).
- Lambang, nama, dan warna resmi institusi tidak boleh dicantumkan di
  antarmuka mana pun — status laporan OJT, bukan produk resmi institusi.

---

## 13. Pertanyaan Terbuka Bagi Pengguna

Beberapa hal berikut tidak bisa dipastikan hanya dari membaca kode dan
dokumen historis — mohon konfirmasi atau lengkapi kalau relevan untuk
penggunaan dokumen ini selanjutnya:

1. **Cakupan dokumen ini** — apakah sudah cukup, atau ada bagian tertentu
   (misalnya rincian rubrik evaluasi AI, atau detail deployment production
   yang belum terdokumentasi di repo) yang perlu ditambahkan?
2. **Status proyek terkini** — apakah masih akurat bahwa evaluasi formal
   dan jalur GDELT CSV otomatis belum dikerjakan sejak `RIWAYAT-PROYEK.md`
   ditulis (7-9 September 2026), atau ada perkembangan sejak itu yang
   belum tercermin di kode yang saya baca?
3. **Tujuan dokumen ini akan dipakai untuk apa** — apakah untuk laporan
   OJT, untuk onboarding kolaborator baru, atau untuk keperluan lain? Ini
   akan menentukan apakah perlu versi yang lebih
   ringkas/formal, atau diagram tambahan (mis. ER diagram penuh, sequence
   diagram autentikasi).
