# Riwayat Proyek: Dashboard Berita Teknologi Pertahanan Internasional

> Dokumen ini adalah **bahan mentah kronologis**, bukan laporan OJT (On the
> Job Training) jadi. Disusun 7 September 2026 untuk dibawa ke sesi lain
> (termasuk Claude Web) sebagai dasar penyusunan laporan OJT. Semua tanggal,
> angka, dan kutipan di bawah diverifikasi langsung dari `git log`, catatan
> siklus prototipe di folder `lainnya/`, dan `brief/PRD.md` (dokumen paling
> mutakhir), bukan ditulis dari ingatan.
>
> **Direvisi 16 September 2026:** proyek berpindah status dari akademik
> (skripsi) menjadi On the Job Training (OJT), dan metodologi pengembangan
> dicatat ulang sebagai **Rapid Application Development (RAD)**
> menggantikan framing Agile/Kanban sebelumnya. Perubahan ini murni pada
> kerangka penamaan metodologi dan istilah konteks proyek — tanggal,
> temuan teknis, angka, dan urutan kejadian nyata di bawah **tidak diubah**.
> "Iterasi N" pada versi dokumen sebelumnya sekarang disebut **Siklus
> Prototipe N**, konsisten dengan filosofi RAD (siklus cepat: rencana
> kebutuhan → desain bersama pengguna → konstruksi → review/cutover),
> bukan sprint Scrum atau kartu Kanban.

## Catatan metodologis penting sebelum membaca

Riwayat commit git proyek ini **tidak mencerminkan seluruh progres**. Commit
terakhir tercatat 20 Agustus 2026, tetapi pekerjaan nyata terus berlanjut
sesudahnya (Siklus 5, Siklus 6, dan perombakan frontend pasca-rapat
1 September 2026) — hanya saja tidak pernah di-commit, melainkan terekam di
berkas `lainnya/CATATAN-SIKLUS-*.md` dan diringkas ulang di `brief/PRD.md`.
Dokumen ini menyusun ulang kronologinya dari gabungan kedua sumber tadi.

Penomoran "Siklus Prototipe" juga **berubah makna beberapa kali** antar
dokumen:

- Brief awal (`brief/project-brief-dashboard-berita-pertahanan-v3.md` §12)
  merencanakan 6 siklus prototipe dengan isi tetap: 1=PoC AI, 2=Pipeline Data
  Inti, 3=Dashboard+Admin, 4=Perluasan Data, 5=Globe 3D+Heatmap,
  6=Evaluasi Formal.
- Beberapa pesan commit awal (`e0733ac`, `a7b2a98`) memakai label "Iterasi 1"
  (istilah lama, sebelum direvisi ke "Siklus 1") untuk pekerjaan yang
  sebenarnya perbaikan/pivot penyedia AI, bukan PoC asli — tampaknya
  menandai "increment ke-1 di sub-proyek itu", bukan nomor siklus global.
- Realisasinya di lapangan bergeser jauh dari rencana: Globe 3D (rencana
  Siklus 5) justru selesai lebih awal, lalu **dibongkar lagi** di Siklus 6
  dan diganti peta 2D. Evaluasi formal (rencana Siklus 6) **belum
  dikerjakan sama sekali** sampai dokumen ini ditulis.

Bagian "Narasi per Siklus Prototipe" di bawah mengikuti **urutan waktu
nyata** (berdasarkan tanggal file/commit), dengan nomor siklus sesuai
dokumen yang paling sering dipakai secara konsisten (brief v3 + catatan
siklus di `lainnya/`), bukan urutan label commit yang membingungkan.

Tiga berkas `README.md` (root, `backend/`, `frontend/`) **sudah usang** —
tidak menyebut peta 2D, pisah halaman, maupun pytest, di titik dokumen ini
pertama ditulis. Dokumen ini memakai `brief/PRD.md` (diperbarui
7 September 2026) dan catatan siklus sebagai sumber kebenaran, bukan README
tersebut.

---

## 1. Pengantar Proyek

**Nama kerja:** Web-Berita_TekMil — Dashboard Berita Teknologi Pertahanan
Internasional. Proyek OJT (On the Job Training), berpotensi juga jadi tool
internal Pussiber (status ini masih belum diputuskan sampai dokumen terbaru).

**Tujuan:** memantau berita teknologi pertahanan dari 10 negara mitra
(Amerika Serikat, Prancis, Turki, Korea Selatan, Rusia, India, Qatar, Italia,
Tiongkok, Australia) plus Indonesia, mencakup 4 matra (darat, laut, udara,
siber — antariksa sengaja dikeluarkan dari cakupan), dengan kriteria inklusi
ketat: artikel harus menyebut entitas konkret (nama sistem senjata,
spesifikasi, atau nilai kontrak), bukan sekadar opini/analisis umum.

**Tiga track kerja, dijembatani satu titik sambung** (`pipeline_harian.py`,
sengaja dipisah agar mudah dipecah jadi microservice terpisah di masa depan):

- **`AI/`** — logika yang butuh penilaian (LLM): klasifikasi relevansi+matra,
  ekstraksi fakta 5W1H internal, sintesis `ringkasan_inti` naratif.
- **`backend/`** — logika deterministik: crawler RSS/GDELT, filter negara,
  filter topik, dedup, API FastAPI, penjadwal.
- **`frontend/`** — dashboard Next.js, tanpa library UI eksternal (semua
  komponen neumorphic buatan sendiri).

**Metodologi pengembangan: Rapid Application Development (RAD).** Alasan
tercatat di brief: requirement masih cair, komponen eksperimental (akurasi
AI belum diketahui di awal), dikerjakan solo dengan satu pembimbing, dan
kebutuhan fitur yang terus berubah membuat pendekatan bertahap-kaku
(Waterfall) atau ritual tim besar (Scrum penuh) dianggap overhead yang tidak
perlu. RAD dipilih karena menekankan pembuatan prototipe kerja secepat
mungkin, disempurnakan lewat siklus berulang bersama pengguna/pembimbing —
persis pola yang terjadi di proyek ini: enam siklus prototipe, tiap siklus
diakhiri review yang bisa mengubah arah siklus berikutnya.

---

## 2. Rencana Awal (Brief v3)

Sebelum eksekusi dimulai, disusun `brief/project-brief-dashboard-berita-pertahanan-v3.md`
berisi rencana 6 siklus prototipe (lihat catatan metodologis di atas), dengan
detail:

- **Rentang waktu data**: cakupan utama Januari 2025-sekarang; filter
  tampilan default 1 Januari 2026-sekarang.
- **Stack rencana awal**: frontend Next.js + react-globe.gl (Three.js) +
  Tailwind + Recharts; backend FastAPI + APScheduler/Celery+Redis; database
  PostgreSQL+PostGIS+Redis+pgvector (opsional); **AI: Claude API** (rencana
  awal, sebelum dua kali pivot — lihat Siklus 1).
- **Desain ringkasan dua tahap**: ekstraksi fakta internal (5W1H, tidak
  ditampilkan ke pengguna) lalu disintesis jadi `ringkasan_inti` — 1-2
  paragraf naratif mengalir, sengaja bukan formulir 5W1H yang kaku mekanis.
  Field database berubah nama dari rencana awal `ringkasan_paragraf` menjadi
  `ringkasan_inti`.
- **Rencana evaluasi formal**: 50-100 sampel ground truth, rubrik skor 1-5,
  confusion matrix untuk klasifikasi matra. (Catatan: sampai dokumen ini
  ditulis, evaluasi ini belum pernah dijalankan — lihat bagian 5.)

---

## 3. Narasi Per Siklus Prototipe

### Siklus 1 — Proof of Concept AI (11-15 Agustus 2026)

Tujuan siklus: buktikan pipeline AI (klasifikasi + ekstraksi + ringkasan)
bisa jalan sebelum data pipeline dibangun besar-besaran.

**Pivot penyedia AI, dua kali**: rencana awal Claude API → **Gemini** (demi
biaya) → akhirnya **Ollama lokal** (15 Agustus 2026). Alasan pivot kedua,
dikutip langsung dari catatan: *"Free tier Gemini (RPD 20 di tier kuat)
hanya memuat ~10 artikel/hari — di bawah kebutuhan crawler harian sejak
Siklus 2."* Angka kuota resmi terkonfirmasi dari dashboard ai.dev
(12 Agustus 2026): tier kuat **RPD 20**, tier lite **RPD 500**; kejadian
nyata *"peak usage 21/20 dan 24/20 (RPD terlewati dua hari berturut-turut,
11-12 Agustus 2026)"*.

**Model final dipilih lewat pengujian berdampingan**: `qwen3:4b` untuk
klasifikasi (jalan ke SEMUA hasil crawl, karena murah), `qwen3:8b` untuk
ekstraksi fakta + ringkasan (hanya artikel yang lolos filter, karena lebih
lambat: 63 detik vs 15 detik per artikel, tapi bersih dari campur bahasa dan
lebih patuh aturan penyebutan entitas).

**Temuan teknis penting** (dari `AI/README.md`):
- *"Mode thinking justru merugikan"* — `qwen3:4b` dengan `think=True`
  makan 32,6 detik vs `think=False` 2,5 detik, hasil klasifikasi identik,
  tapi ekstraksi fakta **rusak** saat thinking menyala (bahasa Inggris
  bocor ke keluaran, tanggal salah tempat).
- *"Structured output menjamin bentuk, bukan isi"* — skema Pydantic selalu
  valid secara struktur, tapi kadang isinya kosong/salah (pernah
  `ringkasan_inti` cuma menyalin judul, 82 karakter).
- *"Contoh di dalam prompt disalin mentah oleh model kecil"* — nama
  alutsista yang dipakai sebagai contoh di prompt malah keluar sebagai
  jawaban karangan pada artikel yang sama sekali tidak menyebutnya.
  Pelajaran yang dicatat: *"prompt hanya meminta, pemeriksaan yang
  membuktikan."*

Perbaikan validasi menyusul di hari yang sama: menolak ringkasan yang malah
menguraikan instruksi alih-alih isi berita, dan memisahkan entitas derau dari
entitas yang dikarang model.

### Siklus 2 — Pipeline Data Inti (11-12 Agustus 2026)

Tujuan siklus (tercatat sebelumnya sebagai "sprint goal", istilah Scrum yang
tidak lagi dipakai): bangun jalur data deterministik (RSS → filter → dedup →
PostgreSQL) tanpa bergantung AI dulu, karena kuota Gemini free tier sudah
habis di hari yang sama saat siklus ini dimulai.

- Hasil ingest nyata pertama: **35 entri diambil → 5 lolos filter → 5
  tersimpan**, semua berstatus `status_ai='menunggu'`.
- **Janes dikeluarkan** dari daftar sumber otomatis karena robots.txt-nya
  memblokir semua bot (`Disallow: /`) — preseden yang dipakai lagi di
  keputusan etika Siklus 4.
- Port PostgreSQL dipindah ke **5433** karena bentrok diam-diam dengan
  instalasi PostgreSQL lokal di 5432 (Windows membiarkan dua proses bind
  port yang sama, koneksi jadi nyasar tanpa error jelas).
- Dari 6 feed yang lolos pemeriksaan etika, hanya **2 (Defense News, Naval
  News)** yang memuat teks artikel penuh di RSS-nya — 4 lainnya cuma
  ringkasan pendek, sengaja ditunda dulu.
- Kendala kuota dihitung eksplisit: *"20 request/hari ÷ 3 request per
  artikel = ~6 artikel/hari. Target pilot 20-30 berita berarti 4-5 hari
  pemrosesan berturut-turut."*
- GDELT dijadikan **prioritas** siklus berikutnya (bukan opsional), karena
  RSS biasa hanya menyimpan 10-25 entri terakhir per sumber.

### Siklus 3 — Dashboard + Admin (12, lalu 19 Agustus 2026)

Sebagian dikerjakan lebih awal dari jadwal brief (mode gelap/terang, filter
dropdown, audit responsive — 12 Agustus, sebelum backend Siklus 2 tuntas),
konsisten dengan filosofi RAD (desain dan konstruksi berjalan berdampingan,
bukan berurutan kaku).

- 19 Agustus: dashboard beralih dari **data dummy ke data nyata** yang
  diambil dari backend, data dummy dihapus dari alur utama.
- Panel admin fungsional: login JWT, input berita manual, antrean pemrosesan
  AI dari panel admin.
- Serangkaian perbaikan UX berturut-turut di hari yang sama: label matra,
  ringkasan ditambahkan ke endpoint list, perbaikan hover/sticky/scroll pada
  panel ringkasan.
- Backend menambah endpoint API publik + relasi negara/entitas yang
  sebelumnya diekstrak AI tapi dibuang begitu saja, tidak disimpan.
- Kegagalan 5xx dari server inferensi AI mulai diperlakukan sebagai
  kegagalan sementara (retry), bukan kegagalan permanen.

### Siklus 4 — Perluasan Data (20 Agustus 2026)

Tujuan siklus (brief §12): perluas cakupan bertahap ke negara mitra lain
di luar pilot.

- **Temuan yang membalik urutan rencana**: GDELT ternyata tidak pernah
  mengembalikan teks artikel penuh, hanya metadata. Dari 10 feed RSS yang
  diuji, **nol** yang memuat teks penuh — ternyata Defense News/Naval News
  di Siklus 2 adalah pengecualian, bukan aturan umum. Akibatnya, pengambil
  halaman artikel (`fetcher_artikel.py`) dikerjakan **lebih dulu**, bukan
  belakangan seperti rencana awal.
- **Keputusan etika "Kelompok B"** untuk sumber The Diplomat dan IDRW:
  robots.txt keduanya mengizinkan `User-agent: *` secara umum, tapi
  memblokir 9 nama bot AI secara eksplisit (termasuk `claudebot`). Diputuskan
  **tetap tidak diambil**, dengan alasan tertulis: *"crawler ini memang bukan
  ClaudeBot. Tetapi sembilan nama yang mereka blokir punya satu kesamaan:
  mengambil teks untuk diberikan ke model bahasa, yang persis dilakukan
  pipeline ini... di bawah nama yang belum sempat mereka daftarkan."* Ini
  jadi preseden kebijakan etika crawler yang dipegang konsisten sampai
  sekarang.
- `fetcher_artikel.py` diuji ke 3 sumber "tidur" (feed yang selama ini
  cuma memberi ringkasan pendek): **6 dari 6 percobaan berhasil** mengambil
  teks penuh (contoh: Opex360 naik dari 524 karakter jadi 3.109 karakter).
- Kata kunci ditambah untuk 6 negara baru (Rusia, India, Qatar, Italia,
  Tiongkok, Australia), termasuk level "kecuali" untuk frasa geografis yang
  menjebak (mis. "South China Sea" tidak boleh otomatis memicu kode negara
  CHN). Uji regresi: **nol** perubahan pada negara-negara lama (34 berita
  lama tetap konsisten), dan 7 kasus jebakan yang disiapkan semuanya lulus.
- Ambang bukti tambahan (mensyaratkan ≥2 pemicu kata kunci) **diukur tapi
  sengaja tidak dipasang** — semua opsi ambang yang dicoba membuang 14-26
  relasi negara yang sebenarnya benar, demi menyingkirkan hanya 6 relasi
  yang lemah.
- GDELT DOC API dicoba pertama kali: rate limit **1 permintaan/5 detik**,
  respons 429 berupa teks biasa bukan JSON (menyulitkan penanganan error),
  bisa menjangkau arsip sampai 2025. Sapuan data sungguhan **gagal
  dijalankan** karena langsung kena cooldown.
- Bug ditemukan dan diperbaiki: `proses_ai()` sebelumnya menghentikan
  **seluruh batch** pada kegagalan pertama apa pun — diperbaiki jadi toleran
  kecuali gagal 3 kali berturut-turut.
- Hasil akhir siklus: berita 34→68, sumber aktif dari 2/5 jadi 5/5, negara
  yang punya kata kunci dari 5/11 jadi 11/11, negara yang muncul sebagai
  pelaku dari 4 jadi 7.
- Kendala lingkungan yang belum diperbaiki permanen: variabel
  `OLLAMA_MODELS` hilang setiap restart server (terjadi 3x dalam sehari
  di siklus ini); perbaikan permanen (junction folder) belum dilakukan.

### Siklus 5 — Perluasan Data (Lanjutan) (21 Agustus 2026)

- Hasil: total berita 68 → **148**; selesai diringkas AI 62 → 109; dilewati
  karena dinilai tidak relevan 6 → 39.
- **Cakupan negara x matra** ditemukan timpang: Amerika Serikat lengkap di
  semua matra, tapi **Tiongkok, Indonesia, dan Italia masih nol berita
  sebagai pelaku sama sekali**; matra siber nyaris kosong kecuali Amerika
  Serikat (4 berita).
- **Keputusan pengguna eksplisit 21 Agustus 2026**: cakupan dicukupkan di
  titik ini dan dilaporkan apa adanya, bukan dianggap cacat pipeline —
  GDELT (jalur untuk memperluas lebih jauh) masih terhalang pembatasan laju.
- Dua bug produksi ditemukan dan diperbaiki:
  1. Field `bahasa` untuk sumber Korea Herald terisi string
     `"The korea Herald"` (bukan kode ISO 2 huruf), melebihi batas
     `VARCHAR(10)` dan membatalkan seluruh transaksi INSERT.
  2. `confidence_score` dari model AI kadang berskala 0-100, padahal
     constraint database mensyaratkan rentang 0.0-1.0 — menghentikan
     pemrosesan batch AI di tengah jalan (24 dari 40 artikel belum sempat
     diproses saat kegagalan terjadi).
- Filter topik diperketat: artikel *"Seventeen's Vernon releases farewell
  single ahead of military enlistment"* sempat lolos filter hanya karena
  mengandung kata "military" — ditambahkan ke daftar `FRASA_BATAL`.

### Siklus 6 — Penyempurnaan Cakupan & Fondasi Pengujian Otomatis
(21 Agustus 2026, diperluas sampai 7 September 2026)

Cakupan dikonfirmasi bersama pengguna sebelum dikerjakan, mengganti rencana
awal: *"Tombol promosi kandidat GDELT... diganti item riset GDELT atas
permintaan pengguna. Evaluasi formal... sengaja tidak masuk cakupan siklus
ini."*

**Bagian pertama (21 Agustus 2026):**
- **Fondasi pytest** dipasang: mula-mula 37 tes (tanpa Docker/jaringan/Ollama),
  mengunci 2 regresi bug dari Siklus 5 (bahasa Korea Herald,
  `confidence_score` di luar rentang) supaya tidak terulang diam-diam.
- **Validasi ulang 10 negara mitra**: keputusan pengguna adalah
  **mempertahankan daftar negara** meski Tiongkok/Indonesia/Italia masih nol
  sebagai pelaku — dicatat sebagai temuan validasi jujur, bukan alasan
  mengubah cakupan brief.
- **Review kata kunci manual**: lembar 52 sampel disiapkan (Rusia 10, India
  10, Qatar 6, Italia 6, Tiongkok 10, Australia 10) untuk dinilai manusia —
  **kolom penilaian belum diisi** sampai dokumen ini ditulis.
- **Riset alternatif GDELT** (`RISET-ALTERNATIF-GDELT.md`): diagnosis ulang
  menemukan blokir 429 dari 20 Agustus sudah lepas sendiri (sekali tes
  berhasil HTTP 200), tapi sapuan nyata 26 kueri **kena batas lagi setelah
  hanya 2 kueri**. Pesan resmi dari GDELT dikutip: *"Please limit requests
  to one every 5 seconds... All high-traffic users should switch to our
  ngrams dataset."* Tujuh jalur dibandingkan (DOC API, Event CSV, GKG,
  NGrams, BigQuery, kontak manual, agregator komersial); rekomendasi
  berperingkat: **BigQuery peringkat 1** (tanpa rate-limit), CSV Event/GKG
  peringkat 2, status quo DOC API peringkat 3.
- **Jalur GDELT CSV/GKG diimplementasikan nyata** (`PANDUAN-CSV-GDELT.md`,
  bukan cuma riset): koreksi penting, GKG terbit **tiap 15 menit** (bukan
  harian seperti dugaan awal), 96 berkas/hari. Keputusan desain: tema GKG
  bawaan (MILITARY/TAX_WEAPONS dll.) **tidak dipakai untuk menyeleksi**
  karena presisinya kasar (~10% saja, ikut meloloskan Colgate India,
  Carlsberg, King Charles) — GKG hanya dipakai sebagai "penemu URL", seleksi
  sesungguhnya tetap memakai `filter_negara.py` + `filter_topik.py` proyek
  yang presisinya ~80%. Hasil uji nyata (data 20 Agustus): 4 berkas GKG →
  **40 kandidat tersimpan**, dibanding DOC API di hari yang sama yang cuma
  dapat 1 kandidat sebelum diblokir setelah 2 kueri. Tiongkok yang sebelumnya
  nol cakupan mendapat 4 kandidat lewat jalur ini. Dua temuan terbuka belum
  diperbaiki: duplikat sindikasi ~32% boros (41 kandidat cuma 29 judul
  unik), dan Rusia condong ke liputan perang umum, bukan teknologi
  pertahanan spesifik. Jalur ini **manual lewat CLI, belum terhubung ke
  penjadwal otomatis** (`scheduler.py`).

**Bagian kedua — perombakan frontend (menyusul rapat dadakan pembimbing,
1 September 2026), dilaporkan lengkap di PRD 7 September 2026:**

Empat keluhan dari rapat yang harus dijawab: web terasa "seperti refresh"
dan lama merender; globe 3D berputar terus walau tidak dilihat; dashboard
terlalu padat dalam satu halaman; font terlalu kecil untuk audiens paruh
baya.

- **Globe 3D dibuang, diganti peta 2D SVG** (proyeksi Equal Earth, memakai
  `d3-geo` + `topojson-client`, menggantikan `react-globe.gl`/Three.js).
  Alasan teknis dikutip dari PRD: *"globe 3D tetap beranimasi (loop
  requestAnimationFrame) walau tidak terlihat di layar, dan menuntun ~1,8 MB
  JavaScript (WebGL) yang tidak lagi diperlukan."* Ini membalik keputusan
  desain sebelumnya yang pernah menetapkan globe 3D dan heatmap-nya sebagai
  syarat wajib — dipertimbangkan ulang dan disetujui di rapat ini.
- **Dashboard dipecah jadi 3 halaman**: Monitoring (`/`, berisi panel
  mingguan + tren), Peta Berita (`/peta-berita`, peta + filter + daftar +
  chart), Tentang Data (`/tentang-data`).
- **Panel Monitoring Mingguan direstrukturisasi**: sintesis AI kini berjalan
  **per matra** (sampai 5 kali panggilan terpisah) plus satu panggilan
  roll-up keseluruhan, menggantikan satu panggilan tunggal atas sampel
  artikel yang dipotong. Hasil: *"cakupan efektif sintesis naik dari ~21%
  menjadi ~87% berita per minggu."*
- **Skala huruf dinaikkan +2px merata** di seluruh token ukuran (11→13,
  ..., 24→28), demi keterbacaan untuk audiens pembimbing/evaluator paruh
  baya.
- **Optimasi performa menyeluruh**: pengambilan data dipindah per-rute
  (dari 5 panggilan API di setiap navigasi menjadi hanya yang relevan per
  halaman), context sesi dipisah dari context data curah, `loading.tsx`
  ditambahkan di semua rute, memoisasi (`React.memo`/`useMemo`) dipasang di
  titik-titik yang sebelumnya nol, `recharts` dipisah jadi bundle lazy-load
  tersendiri.
- **Hasil terukur**: ukuran JavaScript statis turun dari **3,1 MB menjadi
  1,3 MB (-58%)**.
- **Test suite bertambah dari 37 menjadi 57 tes** seiring perombakan ini
  (bukan kontradiksi — 37 adalah angka di titik 21 Agustus, 57 adalah angka
  setelah pengujian tambahan ditulis untuk perubahan frontend/backend
  berikutnya).
- PRD.md (`brief/PRD.md`) diperbarui menyeluruh 7 September 2026 untuk
  mencerminkan semua perubahan di atas, mengikuti template PRD yang sudah
  ada sejak awal.

---

## 4. Keadaan Proyek Saat Ini (per 7 September 2026, dari `brief/PRD.md`; dua baris terakhir tabel diperbarui 28 September 2026 menyusul bagian 5d)

Kutipan angka status terverifikasi langsung: *"11 negara berkata kunci,
11 sumber terdaftar (plus 12 kandidat ditolak atas dasar etika), 438 berita
nyata di basis data (284 selesai diringkas AI, 5 gagal, 149 dilewati karena
dinilai tidak relevan), sepuluh dari sebelas negara sudah muncul sebagai
pelaku (Indonesia belum)."*

Ringkasan angka kunci lain:

| Metrik | Nilai |
|---|---|
| Total berita di database | 438 |
| Selesai diringkas AI / gagal / dilewati | 284 / 5 / 149 |
| Negara berkata kunci | 11 dari 11 |
| Negara sebagai pelaku | 10 dari 11 (Indonesia = 0) |
| Sumber terdaftar / ditolak etika | 11 / 12 |
| Porsi berita Amerika Serikat (dari yang berperan pelaku) | turun dari ~69% menjadi ~50% |
| Jumlah tes otomatis (pytest) | 82 (57 per 7 September, +16 tes fitur PDF 28 September) |
| Ukuran JavaScript statis frontend | 1,3 MB (dari 3,1 MB, -58%) |
| Cakupan efektif sintesis mingguan per matra | ~87% (dari ~21% sebelum per-matra) |
| Ekspor PDF laporan mingguan (format Nota Dinas) | Selesai, 28 September 2026 (lihat bagian 5d) |

---

## 5. Isu Terbuka & Catatan Kejujuran Data

Sesuai prinsip produk yang tercatat di `PRODUCT.md`: *"Kejujuran data
mengalahkan kesan lengkap. Sumber dengan nol berita tetap ditampilkan apa
adanya. Angka yang memalukan lebih berguna daripada angka yang rapi."*
Isu-isu berikut sengaja tidak ditutupi:

1. **Indonesia masih nol berita sebagai pelaku.** Penyebab yang tercatat di
   PRD: *"Tiga dari empat media Indonesia yang diperiksa (Antara, Tempo,
   Republika) memblokir claudebot, sehingga liputan Indonesia atas
   pertahanannya sendiri hampir seluruhnya tertutup bagi crawler otomatis."*
2. **Evaluasi formal belum dikerjakan.** Rencana awal (50-100 sampel ground
   truth, rubrik 1-5, confusion matrix) tetap belum dijalankan sampai
   dokumen ini ditulis — ini kemungkinan besar pertanyaan pertama
   pembimbing/evaluator OJT saat presentasi akhir.
3. **KPI (bagian 7 PRD) masih draf**, belum disahkan pembimbing: skor
   rubrik ringkasan target ≥4/5, precision/recall klasifikasi ≥80%, presisi
   kata kunci negara ≥80% (disepakati sebagai target tapi belum bisa dinilai
   karena lembar review 52 sampel belum diisi manusia).
4. **Tiga README (root, `backend/`, `frontend/`) sempat tertinggal jauh**
   dari keadaan nyata pada titik dokumen ini pertama ditulis — sudah
   diperbarui menyusul revisi 16 September 2026 di atas, tapi tetap perlu
   dicek ulang terhadap kode sebelum dipakai sebagai rujukan tunggal.
5. **Status akademik-murni vs tool operasional Pussiber** (brief §14) masih
   belum diputuskan sampai dokumen PRD terbaru — sekarang lebih tepat
   disebut status OJT-murni vs operasional, menyusul perubahan konteks
   proyek dari skripsi ke OJT.
6. **Jalur GDELT CSV/GKG baru berjalan manual lewat CLI**, belum terhubung
   ke penjadwal otomatis (`scheduler.py`).
7. Dua temuan teknis kecil yang belum diperbaiki: duplikat sindikasi ~32%
   pada jalur GDELT CSV, dan liputan Rusia yang condong ke berita perang
   umum alih-alih teknologi pertahanan spesifik.

---

## 5b. Siklus Tambahan — Login Wajib Tiga Peran (9 September 2026)

Menyusul diskusi kebutuhan aktor yang jelas untuk laporan OJT, dashboard
yang sebelumnya terbuka (hanya panel admin butuh login) diubah jadi login
wajib untuk semua halaman, dengan tiga peran:

- **Pengguna** (baca saja): cocok dengan persona utama (Pembimbing
  Lapangan/Tim Evaluasi OJT) dan persona sekunder (atasan Kasubbid/Kabid).
- **Pengelola**: tambah/sunting/proses ulang berita.
- **Admin**: semua hak Pengelola, plus hapus berita permanen dan manajemen
  akun (`/admin/akun`).

**Keputusan desain kunci**: kontrol akses dibuat nyata sampai lapisan API
(bukan cuma gerbang tampilan) — terbukti lewat `curl` tanpa token ke
endpoint mana pun (kecuali `/api/auth/login` dan `/health`) yang sekarang
membalas 401. Token JWT dipindah dari `localStorage` ke cookie httpOnly,
disimpan di origin Next.js lewat route handler (`/api/sesi`,
`/api/teruskan/...`) supaya Server Component (yang mengambil data dashboard)
tetap bisa meneruskannya sebagai header `Authorization` ke backend tanpa
JavaScript di peramban pernah menyentuh tokennya. Konsekuensi teknis yang
diterima sadar: kelima rute yang sebelumnya statis (hasil optimasi 1
September) berubah jadi dinamis karena membaca cookie — trade-off yang
dianggap sepadan demi kontrol akses yang benar-benar bisa dibuktikan, bukan
sekadar diklaim.

Next.js 16 mengganti konvensi `middleware.ts` menjadi `proxy.ts` — hal ini
diverifikasi langsung dari dokumentasi di `node_modules/next/dist/docs/`
sebelum diimplementasikan, karena inilah persis jenis perubahan yang
diperingatkan `frontend/AGENTS.md`.

Cakupan yang sengaja TIDAK dikerjakan di siklus ini: tabel log aktivitas
(audit trail), kolom nama lengkap/jabatan pada akun (cukup username +
peran), dan halaman "lupa kata sandi" (reset dilakukan admin).

---

## 5c. Siklus Tambahan — Pemisahan Matra dari Kategori Tambahan (24 September 2026)

Menyusul masukan bahwa "matra" secara doktrin TNI hanya berarti tiga
angkatan (darat/laut/udara), sementara sistem sebelumnya memperlakukan
"siber" dan "lintas-matra" sebagai matra keempat/kelima yang sejajar —
kelemahan konseptual yang melemahkan ketepatan istilah di laporan.

**Temuan sebelum perubahan** (distribusi 612 baris klasifikasi saat itu):
darat 42, laut 96, udara 187, siber 49, **lintas-matra 240 (39%, kategori
TERBESAR)**. Ditemukan juga bahwa prompt AI meminta "lintas-matra" untuk
DUA arti berbeda sekaligus: operasi/latihan gabungan sungguhan lintas
matra, ATAU berita kebijakan/anggaran/industri umum tanpa domain
spesifik — kemungkinan besar penyebab kategori itu jadi yang terbesar.

**Keputusan desain**: matra dipersempit murni 3 nilai (darat/laut/udara),
kolom baru `kategori_tambahan` (siber/lintas-matra/kebijakan-umum, nilai
baru) menampung kategori non-doktrinal, dijaga CHECK constraint database
supaya tepat satu dari matra/kategori_tambahan terisi per baris. AI (dan
admin input manual) tetap membuat SATU keputusan klasifikasi dari enam
nilai gabungan — backend yang memutuskan kolom mana yang menyimpannya
(`pisah_klasifikasi_operasi()`), bukan AI membuat dua keputusan terpisah.
Migrasi database murni memindahkan nilai (SQL, tanpa AI) untuk kolom
siber; untuk 240 baris lama "lintas-matra", AI dipanggil ulang HANYA
membaca `alasan_klasifikasi` yang sudah tersimpan (bukan teks berita
utuh) untuk memutuskan tetap "lintas-matra" atau pindah ke
"kebijakan-umum" — hasil nyata: **155 tetap lintas-matra, 85 pindah
kebijakan-umum, 0 gagal**, mengonfirmasi dugaan bahwa sebagian besar
bucket lama sebenarnya kebijakan umum, bukan operasi gabungan genuin.

Prompt klasifikasi AI (`AI/summarizer/prompts.py`) ditulis ulang untuk
membedakan tegas kriteria matra (satu angkatan jelas) dari kriteria
kategori tambahan (siber: domain tanpa keterikatan angkatan;
lintas-matra: SUNGGUH >=2 angkatan disebut eksplisit; kebijakan-umum:
selainnya) — memperbaiki celah kriteria ganda yang jadi akar penyebab.

Cakupan yang sengaja TIDAK dikerjakan: model matra-utama + flag
independen (siber/lintas-matra sebagai penanda yang bisa menyala
bersamaan dengan matra) — butuh klasifikasi ulang 612 berita dari teks
penuh, ditolak demi biaya.

---

## 5d. Siklus Tambahan — Ekspor Laporan Mingguan sebagai PDF (24-28 September 2026)

Menyusul permintaan langsung Kapus Siber Inteltekhan: laporan mingguan yang
selama ini hanya tampil di panel Monitoring perlu bisa diunduh sebagai PDF
mengikuti format nota dinas instansi (contoh format diberikan langsung oleh
atasan), berisi halaman depan (kop surat, nomor naskah dinas, Kepada/Dari/
Hal, Dasar, tanda tangan, paraf) dan Lampiran "Hasil Analisis Intelijen
Teknologi Pertahanan" per matra: Fakta, Analisis (Kelebihan, Kekurangan,
Perbandingan dengan Alutsista Indonesia, Benefit), lalu Kesimpulan dan
Saran keseluruhan.

**Keputusan desain kunci — topik unggulan dipilih data, bukan AI**: alih-alih
meminta AI memilih sendiri isu paling menonjol minggu itu (rawan bias/tidak
bisa diaudit), `pilih_topik_matra()` menghitung skor murni dari database
(jumlah berita + bobot tier kredibilitas sumber + jumlah sumber berbeda)
untuk tiap entitas alutsista yang disebut. AI baru masuk SETELAH topik
ditentukan, lewat empat panggilan kecil berurutan per topik (Fakta,
Kelebihan+Kekurangan, Perbandingan+Benefit, Kesimpulan+Saran) — pola yang
sama dengan sintesis per-matra Siklus 6 (tugas kecil bertahap menghasilkan
tulisan lebih baik dari model 8B dibanding satu tugas besar sekaligus).

**Bug ditemukan dan diperbaiki lewat pengujian langsung terhadap data
produksi** (bukan cuma data sintetis): entitas "Rafale" pada data nyata
bertaut ke 8 artikel lewat `BeritaEntitas`, tapi mayoritas topik utamanya
BUKAN Rafale sama sekali — artikel Kroasia soal peluncur K239 Chunmoo
(Korea Selatan) yang cuma menyinggung sekilas "Kroasia sedang meng-upgrade
Rafale lamanya", artikel Jepang-India yang menyebut "India juga
mengoperasikan Rafale". AI tidak mengarang (kata "Rafale" memang ada di
teks sumber), tapi skor pemilihan topik yang terlalu longgar. Diperbaiki
dengan mensyaratkan entitas disebut di JUDUL artikel, bukan cuma di badan
teks manapun — pada data nyata, topik "Udara" berubah dari "Rafale" (isi
Fakta-nya malah cerita Kroasia/Jepang/Jerman) menjadi "Tejas" (1 artikel,
benar-benar tentang Tejas).

**Sumber "Perbandingan dengan Alutsista Indonesia" diganti dari berkas
manual jadi pencarian di database sendiri**: rencana awal memakai berkas
JSON kurasi manusia (`alutsista_indonesia.json`), tapi tim tidak punya
akses menyusun data resmi inventaris TNI. Diganti `cari_referensi_indonesia()`
yang mencari berita ber-tag Indonesia yang sudah dikumpulkan CRAWLER SENDIRI,
lintas seluruh riwayat data (bukan cuma minggu berjalan — liputan Indonesia
sendiri terbukti sangat tipis, lihat bagian 5 poin 1). Bug kedua ditemukan
dengan pola sama (uji ke data nyata): artikel CNN Indonesia "Daftar
Alutsista Baru Indonesia di Era Prabowo" (menyebut Indonesia sudah punya
Rafale) sempat terlewat karena artikel itu diklasifikasi `kategori_tambahan`
("kebijakan-umum", roundup lintas-alutsista), bukan matra "udara" spesifik
— filter matra yang terlalu ketat, dilonggarkan supaya kata kunci topik
saja yang menjaga relevansi.

**Font Arial diminta atasan, diganti Liberation Sans**: Arial sendiri
berlisensi Microsoft (tidak boleh dibundel ke repo/server). Liberation
Sans dipilih sebagai gantinya — proyek Red Hat yang metrik lebar hurufnya
SENGAJA dibuat identik dengan Arial, berlisensi SIL OFL bebas dipakai
ulang, diunduh langsung dari rilis resminya. Font ini juga menutup bug
terpisah: nama tempat asing seperti "Lielvārde" (Latvia) tercetak kotak
hitam pada Helvetica bawaan ReportLab (hanya mendukung Latin-1/WinAnsi).

**Format penomoran disamakan persis dengan contoh dari atasan** — tiga gaya
berbeda tergantung level (bukan satu gaya seragam seperti draf pertama):
huruf-titik (`a.`) untuk daftar topik di Pendahuluan dan butir Fakta,
angka-titik (`1.`) untuk Kesimpulan dan Saran, angka-kurung (`1)`) HANYA
untuk butir di dalam Kelebihan/Kekurangan/Perbandingan/Benefit.

Hasil: PDF laporan mingguan format Nota Dinas lengkap (halaman depan +
Lampiran Hasil Analisis Intelijen Teknologi Pertahanan), diunduh lewat
tombol di panel Monitoring atau `GET /api/mingguan/{periode}/pdf`. Test
suite bertambah dari 57 jadi 82 (16 tes baru khusus fitur ini: pemilihan
topik, pencarian referensi Indonesia, label periode, smoke test render
PDF).

Cakupan yang sengaja TIDAK dikerjakan di siklus ini: integrasi API
pencarian web untuk memperluas referensi alutsista Indonesia di luar data
yang sudah dikumpulkan sendiri (dipertimbangkan, ditunda ke fase deploy
karena butuh keputusan penyedia+biaya), dan penyuntingan draf oleh analis
sebelum PDF diekspor (AI memilih dan menulis sepenuhnya otomatis, sesuai
keputusan pengguna).

---

## 6. Penutup

Dokumen ini adalah kumpulan fakta kronologis mentah — belum dipetakan ke
struktur bab laporan OJT sesuai pedoman institusi/kampus yang berlaku.
Pemetaan itu sengaja dikerjakan di sesi terpisah (termasuk kemungkinan di
Claude Web), setelah kerangka bab yang dipakai diketahui. Semua kutipan dan
angka di atas bisa dipakai langsung sebagai bahan sitasi internal (mis. bab
metodologi bisa mengambil bagian 2-3, bab hasil dapat mengambil bagian 3-4,
bab kesimpulan dapat mengambil bagian 5).
