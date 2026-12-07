# Product Requirements Document (PRD)
## Dashboard Berita Teknologi Pertahanan Internasional (Web-Berita_TekMil)

> Disusun berdasarkan `PRODUCT.md`, `brief/project-brief-dashboard-berita-pertahanan-v3.md`, `brief/ringkasan-tampilan-website.md`, dan `backend/README.md`, diperbarui 28 September 2026 setelah fitur ekspor laporan mingguan sebagai PDF (format Nota Dinas + Lampiran Hasil Analisis Intelijen Teknologi Pertahanan) ditambahkan atas permintaan atasan (menyusul taksonomi matra dipisah dari kategori tambahan non-matra 24 September 2026, login wajib tiga peran 9 September 2026, dan penuntasan Siklus 6 termasuk perombakan frontend pasca-rapat dadakan pembimbing 1 September 2026). Bagian yang tidak punya sumber terdokumentasi ditandai eksplisit sebagai draft/usulan, bukan angka final.

---

## 1. Informasi Proyek

**Nama produk:** Web-Berita_TekMil, disebut juga "Dashboard Berita Teknologi Pertahanan Internasional" di dokumen brief.

**Deskripsi singkat:** Web dashboard yang mengumpulkan, meringkas dengan AI, dan memvisualisasikan berita teknologi pertahanan dari Indonesia dan negara-negara mitra kerja sama militernya, ditampilkan lewat peta dunia 2D interaktif dengan heatmap, daftar berita, panel ringkasan mingguan per matra, dan grafik statistik, terbagi ke tiga halaman (Monitoring, Peta Berita, Tentang Data).

**Konteks:** Proyek dikembangkan sebagai bagian dari On the Job Training (OJT). Statusnya laporan OJT, bukan produk resmi institusi, sehingga tidak mencantumkan lambang, nama, atau warna resmi institusi mana pun di antarmuka.

**Status saat ini:** Siklus 1 sampai 6 sudah selesai. Sistem sudah berfungsi nyata, bukan mockup: 11 negara berkata kunci, 11 sumber terdaftar (plus 12 kandidat ditolak atas dasar etika, terdokumentasi beserta alasannya), 438 berita nyata di basis data (284 selesai diringkas AI, 5 gagal, 149 dilewati karena dinilai tidak relevan), sepuluh dari sebelas negara sudah muncul sebagai pelaku (Indonesia belum, lihat bagian 8).

Siklus 6 ("Penyempurnaan Cakupan & Fondasi Pengujian Otomatis") menutup empat tugas: fondasi test suite pytest, validasi ulang cakupan 10 negara, review manual kata kunci 6 negara baru, dan riset alternatif GDELT — lalu diperluas dengan perombakan frontend (peta 2D, pemisahan halaman, kenaikan skala huruf, optimasi performa) menyusul arahan langsung pembimbing pada rapat dadakan 1 September 2026. Satu langkah manusia dari Siklus 6 masih menunggu: lembar review kata kunci sudah dibuat tapi belum diisi (lihat bagian 4 dan 8).

Menyusul permintaan atasan (Kapus Siber Inteltekhan) 24-28 September 2026, laporan mingguan kini bisa diunduh sebagai PDF format Nota Dinas: halaman depan (kop surat, nomor, Kepada/Dari/Hal, Dasar, tanda tangan, paraf) dan Lampiran "Hasil Analisis Intelijen Teknologi Pertahanan" berisi topik unggulan per matra (dipilih otomatis dari data, bukan AI) dengan struktur Fakta/Kelebihan/Kekurangan/Perbandingan dengan Alutsista Indonesia/Benefit/Kesimpulan/Saran (lihat bagian 4 dan 6). Test suite bertambah dari 57 menjadi 82.

---

## 2. Objektif & Latar Belakang

**Masalah yang ingin diselesaikan:** Informasi tentang perkembangan teknologi pertahanan dari negara-negara mitra kerja sama militer Indonesia tersebar di banyak sumber (media resmi, media spesialis pertahanan, kanal kementerian), dalam volume yang sulit dipantau satu per satu, dan sering bercampur dengan berita diplomatik yang tidak menyebut substansi teknis konkret.

**Kenapa dibuat:** Sistem OSINT terpusat yang menyaring berita berdasarkan kriteria inklusi ketat (harus menyebut entitas konkret: nama sistem senjata, spesifikasi teknis, atau nilai kontrak), meringkasnya secara otomatis dengan AI, dan memetakannya per negara serta per matra (darat, laut, udara — tiga angkatan doktrinal TNI, lihat bagian 8) supaya pola dan sebaran informasi bisa dibaca cepat tanpa membaca setiap artikel utuh.

**Tiga hal yang membedakan dari agregator berita sejenis** (dari `PRODUCT.md`):
1. **Pipeline AI berjalan lokal.** Teks berita tidak pernah keluar dari mesin yang menjalankannya, pertimbangan yang relevan kalau sistem ini dipakai instansi.
2. **Kepatuhan yang ditampilkan, bukan diklaim.** Sumber yang memblokir perayap AI ditolak walau secara teknis bisa diambil, dan alasan penolakan tiap sumber ditampilkan terbuka di halaman Tentang Data.
3. **Ambang inklusi yang sempit.** Berita harus menyebut entitas konkret, bukan berita diplomatik yang kebetulan menyebut nama negara.

**Definisi sukses** (dari `PRODUCT.md`): jangka pendek, pembimbing/evaluator OJT dapat memahami sebaran dan isi data tanpa dijelaskan, dan dapat memverifikasi bahwa datanya nyata. Jangka panjang, analis dapat memantau perkembangan tanpa membaca setiap artikel utuh.

---

## 3. Target Pengguna (Persona)

### Persona utama (aktif sekarang): Pembimbing Lapangan / Tim Evaluasi OJT

- **Konteks pemakaian:** sesi presentasi sekali atau dua kali, berdurasi pendek. Sebagian penilaian terjadi saat layar dilihat tanpa penjelasan lisan yang menyertainya.
- **Kebutuhan:** memahami cakupan dan isi data secara mandiri tanpa perlu diarahkan, dan bisa memverifikasi bahwa data yang ditampilkan nyata (bukan data sampel/dummy).
- **Karakteristik:** bukan pemakai berulang, tidak punya waktu mempelajari antarmuka, umumnya berusia paruh baya — jadi keterbacaan (ukuran huruf, kontras) diperlakukan sebagai kebutuhan aksesibilitas nyata, bukan preferensi kosmetik (lihat bagian 6, perombakan tipografi 1 September 2026).

**Catatan istilah:** dokumen ini memakai "OJT" (On the Job Training) untuk menggantikan istilah skripsi/tugas akhir yang dipakai pada versi dokumen sebelumnya, menyusul perubahan status proyek dari akademik menjadi On the Job Training.

### Persona sekunder (visi jangka panjang, belum jadi target resmi): Analis Pussiber

- Disebut di `PRODUCT.md` dan brief sebagai arah pengembangan potensial, **bukan target pengguna resmi saat ini**. Status "murni OJT atau diarahkan jadi tool operasional" masih belum diputuskan (lihat brief bagian 14).
- Jika suatu saat diaktifkan, kebutuhannya berbeda dari persona utama: kecepatan baca, konsistensi, dan kepadatan informasi untuk kunjungan berulang/rutin, bukan sesi sekali lihat. Pemisahan halaman Monitoring vs Peta Berita (bagian 4) mulai mengarah ke kebutuhan ini: ringkasan cepat terpisah dari eksplorasi mendalam.

### Peran teknis (bukan persona pengguna, tapi role akses)

Login wajib diterapkan 9 September 2026 (sebelumnya dashboard terbuka tanpa
akun, hanya panel admin yang butuh login). Tiga peran, dibedakan sampai
lapisan API (bukan cuma tampilan):

- **`pengguna`**: baca saja (Monitoring, Peta Berita, Tentang Data). Cocok
  dengan persona utama (Pembimbing Lapangan/Tim Evaluasi OJT) dan persona sekunder
  (atasan seperti Kasubbid/Kabid, jika status operasional Pussiber
  diaktifkan).
- **`pengelola`**: semua hak `pengguna`, plus tambah/sunting/proses ulang
  berita lewat panel admin.
- **`admin`**: semua hak `pengelola`, plus hapus berita permanen dan
  manajemen akun (`/admin/akun`: tambah akun, ubah peran, nonaktifkan,
  reset kata sandi).

Tidak ada registrasi mandiri: akun admin pertama dibuat lewat CLI
(`python -m app.seed_admin`), akun berikutnya (peran apa pun) dibuat admin
lewat halaman Kelola Akun.

---

## 4. Fitur Utama & Prioritas

Prioritas disusun MoSCoW berdasarkan brief bagian 8 (rencana fitur) dan status implementasi aktual, diverifikasi langsung terhadap basis data dan kode per 7 September 2026.

### Must-Have (sudah diimplementasikan dan berjalan)

| Fitur | Status |
|---|---|
| Peta dunia 2D interaktif (proyeksi Equal Earth) dengan penanda negara berberita | Selesai. Menggantikan globe 3D (react-globe.gl/Three.js) pada Siklus 6 — lihat bagian 6 untuk alasan teknis |
| Klik penanda negara memfilter daftar berita | Selesai |
| Filter: negara, matra (darat/laut/udara, baris pill terpisah) dan kategori tambahan non-matra (siber/lintas-matra/kebijakan-umum, baris pill terpisah), bentuk kerja sama, rentang tanggal | Selesai. Dipisah jadi dua baris filter sejak 24 September 2026 — siber dan lintas-matra bukan matra doktrinal TNI, menyamakannya dengan matra melemahkan ketepatan istilah |
| Daftar berita berbentuk kartu (judul, sumber, tanggal, label matra) | Selesai |
| Panel ringkasan berita (klik berita menampilkan ringkasan AI tanpa pindah halaman) | Selesai |
| Grafik statistik per negara dan per matra | Selesai |
| Mode tampilan terang/gelap | Selesai |
| Halaman "Tentang Data": statistik ringkas, tabel sumber, aturan pengambilan data, catatan media yang dikecualikan | Selesai. Kini Server Component murni (tanpa JS client yang tidak perlu) |
| **Panel Monitoring Mingguan**: halaman tersendiri (`/`), berisi chart tren volume berita, ranking alutsista terpopuler, ringkasan + saran naratif hasil sintesis AI, DAN rincian per matra (3 kategori) plus per kategori tambahan non-matra (3 kategori) yang bisa dipilih lewat dua baris pemilih terpisah — plus daftar artikel minggu berjalan yang ikut pilihan tersebut | Selesai. Dihitung per minggu berdasarkan `tanggal_terbit`, dijadwalkan otomatis tiap Senin. Simpulan/saran keseluruhan adalah roll-up hasil sintesis dari keenam simpulan (3 matra + 3 kategori tambahan), bukan sampel artikel mentah — cakupan efektif sintesis naik dari ~21% menjadi ~87% berita per minggu dibanding versi sebelum per-kategori |
| Halaman "Peta Berita" (`/peta-berita`) terpisah dari Monitoring: peta, filter, daftar berita, ringkasan, dan tiga chart pendukung | Selesai (Siklus 6). Dulu satu halaman gabungan; dipisah supaya pemilih matra di Monitoring tidak ambigu dan halaman tidak terlalu padat |
| Login wajib tiga peran (pengguna/pengelola/admin), token JWT via cookie httpOnly | Selesai. Menggantikan login admin-saja + dashboard terbuka; API ikut terkunci (bukan cuma gerbang tampilan), diverifikasi langsung: permintaan tanpa token ke endpoint mana pun (kecuali `/api/auth/login` dan `/health`) ditolak 401 |
| Halaman Kelola Akun (`/admin/akun`), peran admin saja | Selesai |
| Form tambah berita manual oleh admin, diproses lewat pipeline AI yang sama seperti crawler | Selesai |
| Daftar berita admin yang bisa disunting/dihapus | Selesai |
| Antrean pemrosesan AI dengan status (berhasil/berjalan/gagal) dan tombol proses ulang | Selesai |
| Crawler RSS + fetcher teks penuh artikel | Selesai |
| Pipeline AI dua tahap (ekstraksi fakta internal lalu ringkasan inti) via Ollama (qwen3:4b untuk klasifikasi, qwen3:8b untuk ringkasan) | Selesai |
| Penjadwal harian otomatis (ingest 06:00, proses AI 07:00, laporan mingguan Senin 08:00) | Selesai |
| Sapuan GDELT sebagai sumber kandidat berita tambahan | Selesai, tapi hanya lewat perintah CLI manual (`--sumber api` atau `--sumber csv`), belum otomatis di penjadwal — lihat bagian 6 dan 8 |
| Pemeriksaan `robots.txt` per sumber, ditampilkan transparan | Selesai (11 sumber aktif, seluruhnya diperiksa; 12 kandidat lain ditolak atas dasar etika dan tercatat beserta alasannya) |
| **Fondasi test suite otomatis (pytest)** | Selesai (Siklus 6). 57 tes, cakupan logika murni (filter negara/topik, parser RSS, fetcher artikel, dedup, skema AI), tanpa Docker/jaringan/Ollama. Dua regresi mengunci dua bug produksi nyata dari Siklus 5 |
| Skala huruf dan kontras diperbesar untuk keterbacaan presentasi OJT | Selesai (Siklus 6, rapat dadakan 1 September 2026). Kenaikan +2px merata lewat token desain, bukan penggantian manual tiap elemen |
| **Ekspor laporan mingguan sebagai PDF format Nota Dinas** (halaman depan kop surat/nomor/Kepada-Dari-Hal/Dasar/tanda tangan/paraf, PLUS Lampiran "Hasil Analisis Intelijen Teknologi Pertahanan" per matra: Fakta, Kelebihan, Kekurangan, Perbandingan dengan Alutsista Indonesia, Benefit, Kesimpulan, Saran) | Selesai. Diminta atasan (Kapus Siber Inteltekhan) mengikuti contoh format nota dinas instansi. Topik unggulan tiap matra dipilih otomatis dari data (skor jumlah berita + tier sumber + keberagaman sumber, entitas harus disebut di judul artikel — bukan disimpulkan AI), lalu diisi lewat empat panggilan AI kecil per topik. Bagian Perbandingan dibatasi ketat ke berita Indonesia yang sudah dikumpulkan sistem sendiri (`cari_referensi_indonesia()`), bukan pengetahuan bawaan model — mencegah AI mengarang alutsista Indonesia yang tidak ada. Dirender `reportlab`, font Arial 12 (via Liberation Sans, pengganti berlisensi bebas karena Arial sendiri berlisensi Microsoft) |

### Should-Have (sebagian berjalan)

| Fitur | Status |
|---|---|
| Cakupan penuh 10 negara mitra x 3 matra | Membaik, belum penuh. Tiongkok dan Italia yang sebelumnya nol berita kini punya cakupan; Indonesia masih nol sebagai pelaku dan Qatar masih sangat tipis (hanya matra udara). Kategori tambahan siber (bukan matra sejak 24 September 2026) tetap paling bolong (hanya Amerika Serikat). Daftar 10 negara **dipertahankan apa adanya** per keputusan pengguna 21 Agustus 2026 — kekosongan dicatat sebagai temuan, bukan alasan mengganti negara (lihat bagian 8) |
| Perluasan sumber berita per negara (menyeimbangkan volume antar negara) | Berjalan. Porsi Amerika Serikat turun proporsional dari ~69% menjadi ~50% dari berita berperan pelaku seiring negara lain bertambah datanya, walau volume absolutnya juga naik |
| Review manual kata kunci 6 negara baru (Rusia, India, Qatar, Italia, Tiongkok, Australia; ambang terima 80%) | **Belum dikerjakan.** Alat pembuat lembar dan penghitung presisi sudah dibangun (`review-kata-kunci --tulis/--hitung`) dan lembar 52 sampel sudah dibuat, tapi kolom penilaian masih 0 dari 52 baris terisi — menunggu langkah manusia |
| Alternatif jalur GDELT selain DOC API | Diriset dan sebagian dibangun. DOC API terbukti bisa dipakai lagi (tidak lagi diblokir keras) tapi sangat rentan batas laju untuk sapuan rutin. Jalur GKG/CSV statis (`fetcher_gdelt_csv.py`) sudah dibangun dan terbukti bekerja (tanpa rate-limit), tapi baru bisa dipanggil manual lewat CLI, belum masuk penjadwal otomatis. Jalur BigQuery — direkomendasikan sebagai peringkat pertama karena tanpa rate-limit sama sekali — **belum dibangun** |
| Promosi kandidat GDELT menjadi berita lewat tombol khusus di antarmuka admin | **Diganti** oleh dua item di atas atas permintaan pengguna 21 Agustus 2026 (lihat Siklus 6). Kandidat GDELT saat ini (41 baris "baru") tetap hanya bisa dipromosikan lewat panel admin manual |

### Could-Have (direncanakan brief, belum dikerjakan)

| Fitur | Status |
|---|---|
| Evaluasi formal: rubrik kualitas ringkasan (skala 1-5) dan confusion matrix klasifikasi matra | **Belum dikerjakan**, sengaja dikeluarkan dari cakupan Siklus 6 atas keputusan pengguna. Data pasangan untuk confusion matrix ada lewat `klasifikasi.matra_ai`, tapi catatan teknis penting: `matra_ai` ditulis sama dengan `matra` untuk setiap baris yang belum dikoreksi admin, jadi crosstab naif atas seluruh baris akan menghasilkan diagonal sempurna yang menyesatkan — hanya baris dengan `dikoreksi_oleh IS NOT NULL` (jumlahnya mendekati nol saat ini) yang membawa sinyal ketidaksepakatan sungguhan |
| pgvector untuk pencarian semantik antar berita | Disebut sebagai opsi fase lanjut di brief, belum diimplementasikan |
| Multi-admin / manajemen banyak akun | Tidak direncanakan di prototipe, hanya relevan jika status OJT-vs-operasional berubah |
| Peta 2D dengan zoom/pan | Sengaja tidak dikerjakan di Siklus 6 (keputusan pengguna) — peta saat ini statis (viewBox tetap, tanpa interaksi zoom) |
| Virtualisasi daftar berita panjang | Sengaja ditolak di Siklus 6 (keputusan pengguna) demi kesederhanaan, walau daftar bisa berisi ratusan baris tanpa virtualisasi |

---

## 5. Alur Pengguna (User Flow)

Sejak login wajib (9 September 2026), setiap flow di bawah diawali: buka
halaman mana pun tanpa sesi -> diarahkan ke `/masuk` -> masuk dengan
username & password -> diarahkan kembali ke halaman yang tadinya dituju.
Langkah ini dihilangkan dari daftar tiap flow di bawah supaya tidak
berulang, tapi berlaku di semuanya.

### Flow A: Pengguna membuka dashboard (halaman Monitoring, `/`)

1. Buka halaman utama, langsung melihat panel Monitoring Mingguan: simpulan naratif AI, saran pemantauan, tren volume 12 minggu terakhir, dan ranking alutsista terpopuler.
2. (Opsional) Pilih satu matra (darat/laut/udara) atau satu kategori tambahan non-matra (siber/lintas-matra/kebijakan-umum) lewat dua baris pemilih; simpulan, saran, ranking, DAN daftar artikel minggu berjalan di bawahnya ikut berubah bersamaan.
3. (Opsional) Pilih periode arsip minggu lalu lewat dropdown; catatan eksplisit muncul kalau daftar artikel tidak ikut berubah mengikuti arsip (daftar artikel selalu merujuk minggu terbaru).
4. Baca daftar "Berita minggu ini", klik satu artikel untuk membuka sumber aslinya di tab baru.
5. (Opsional) Klik "Unduh PDF (Nota Dinas)" untuk mengunduh laporan periode yang sedang tampil sebagai PDF siap edar.

### Flow B: Pengguna menjelajah peta dan seluruh data (halaman Peta Berita, `/peta-berita`)

1. Dari navigasi atas, buka "Peta Berita".
2. Lihat peta dunia 2D dengan penanda negara berberita (heatmap warna).
3. (Opsional) Arahkan kursor ke satu negara di peta untuk menyorot; klik untuk mengunci fokus, daftar berita di sampingnya otomatis tersaring untuk negara itu.
4. (Opsional) Gunakan kotak filter untuk mempersempit tampilan berdasarkan negara, matra, bentuk kerja sama, dan rentang tanggal.
5. Baca daftar berita berbentuk kartu (judul, sumber, tanggal, label matra).
6. Klik satu kartu berita, panel ringkasan di bawahnya menampilkan ringkasan inti (dibuat AI) tanpa pindah halaman.
7. Lihat grafik statistik jumlah berita per negara/matra sebagai gambaran umum sebaran data.
8. (Opsional) Buka halaman "Tentang Data" untuk memverifikasi asal data: daftar sumber, status pemeriksaan `robots.txt`, dan media yang sengaja dikecualikan beserta alasannya.
9. (Opsional) Ganti mode tampilan terang/gelap — berlaku di semua halaman.

### Flow C: Pengelola/admin menambah berita manual

1. Masuk dengan akun peran pengelola atau admin (peran pengguna tidak
   punya akses ke `/admin`, langsung dilempar balik ke Monitoring).
2. Isi form tambah berita: judul, sumber, link (opsional), tanggal terbit, negara, matra, dan teks berita/ringkasan mentah.
3. Submit. Teks yang dimasukkan otomatis masuk pipeline AI yang sama dengan alur crawler (ekstraksi fakta lalu ringkasan inti lalu klasifikasi operasi: matra atau kategori tambahan), tidak ada toggle terpisah "mode AI vs manual".
4. Pantau antrean pemrosesan AI: status berhasil, sedang berjalan, atau gagal.
5. Jika gagal, tekan tombol untuk memproses ulang.
6. Setelah berhasil, berita muncul di daftar admin, bisa disunting kapan saja (dihapus permanen hanya oleh peran admin), dan otomatis tampil juga di halaman Peta Berita.

### Flow D: Admin mengelola akun (`/admin/akun`)

1. Masuk dengan akun peran admin (peran lain dilempar balik ke `/admin` atau `/`).
2. Tambah akun baru: username, password, pilih peran.
3. Ubah peran atau nonaktifkan akun lain kapan saja; akun sendiri tidak bisa dinonaktifkan atau diturunkan perannya sendiri (pengaman agar admin tidak mengunci dirinya keluar).
4. Reset kata sandi akun lain lewat tombol khusus.

---

## 6. Persyaratan Teknis & Desain

### Stack Frontend

- **Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4**
- **Peta 2D SVG** (proyeksi Equal Earth via `d3-geo` + `topojson-client`) untuk sebaran negara dengan heatmap — menggantikan `react-globe.gl`/Three.js sejak Siklus 6. Alasan: globe 3D tetap beranimasi (loop `requestAnimationFrame`) walau tidak terlihat di layar, dan menuntun ~1,8 MB JavaScript (WebGL) yang tidak lagi diperlukan. Peta 2D tidak beranimasi di luar bidang pandang dan menghapus seluruh dependensi WebGL dari bundle
- Chart untuk statistik (`recharts`): timeline, tren mingguan per negara, per negara, per matra — dipisah dari bundle utama lewat pemuatan malas (`next/dynamic`) sejak Siklus 6
- Tiga rute halaman (`/` Monitoring, `/peta-berita` Peta Berita, `/tentang-data`), masing-masing mengambil datanya sendiri di Server Component alih-alih satu context data bersama di root — navigasi ke halaman admin tidak lagi ikut menembak API yang tidak dipakainya
- Rangka muat (`loading.tsx`) per rute
- **Login wajib, token JWT disimpan sebagai cookie httpOnly** (bukan localStorage): route handler `/api/sesi` (login/logout) dan `/api/teruskan/...` (penerus terautentikasi untuk panggilan dari Client Component) menaruh dan membaca cookie di server, JavaScript di peramban tidak pernah menyentuh token. Gerbang cepat `src/proxy.ts` (Next.js 16 mengganti konvensi `middleware.ts`) memeriksa cookie ADA atau tidak untuk penghematan navigasi; batas keamanan sesungguhnya tetap di backend
- Komponen UI custom (neumorphic), dark/light theme, skala huruf +2px merata (Siklus 6, demi keterbacaan presentasi OJT)
- Ukuran JavaScript statis turun dari 3,1 MB menjadi 1,3 MB (-58%) setelah perombakan Siklus 6, terutama dari penghapusan Three.js/react-globe.gl

### Stack Backend

- **FastAPI (Python)** untuk REST API, dipisah router publik (read-only) dan router admin (tulis)
- **PostgreSQL** (via Docker, port host 5433) dengan **SQLAlchemy 2.0** sebagai ORM
- **JWT tiga peran** (pengguna/pengelola/admin) via `python-jose` + `bcrypt` langsung (bukan `passlib`, lihat catatan kompatibilitas di `auth.py`). Dependency `pengguna_saat_ini` (butuh login) dan `butuh_peran(*peran)` (butuh peran tertentu) melindungi seluruh router kecuali `/api/auth/login` dan `/health`. Akun admin pertama dibuat lewat CLI (`app.seed_admin`), akun berikutnya lewat `/api/akun` (admin saja); tidak ada endpoint registrasi mandiri
- **APScheduler** untuk penjadwalan crawler harian, laporan mingguan (Senin), dan sapuan GDELT (masih manual, lihat di bawah)
- **pytest** (Siklus 6) untuk fungsi murni (filter, parser, fetcher, skema AI), terpisah dari `requirements.txt` produksi
- **`reportlab`** untuk render PDF laporan mingguan (Nota Dinas + Lampiran), murni Python tanpa dependensi sistem (bukan wkhtmltopdf/Chromium) supaya aman dipasang di server deploy mana pun. Font Arial diganti **Liberation Sans** yang dibundel di repo (`backend/app/fonts/`) — metrik lebar hurufnya sengaja dibuat identik dengan Arial (proyek Red Hat) dan berlisensi SIL OFL bebas dipakai ulang, beda dari Arial sendiri yang berlisensi Microsoft

### Stack Crawling/Ingestion

- `feedparser` untuk RSS resmi
- Fetcher teks penuh artikel dari halaman (daftar putih domain)
- **GDELT DOC API 2.0**: masih bisa dipakai (tidak lagi diblokir keras seperti 20 Agustus 2026), tapi sangat rentan batas laju untuk sapuan rutin — kena batas lagi setelah hanya 2 kueri berturut pada pengujian terakhir
- **GDELT GKG/CSV statis** (`fetcher_gdelt_csv.py`, Siklus 6): jalur baru tanpa rate-limit sama sekali, mengunduh berkas GKG langsung dari `data.gdeltproject.org` alih-alih memanggil API kueri. Terbukti bekerja (40 kandidat tersimpan dari 4 berkas percobaan), tapi **hanya bisa dipanggil manual lewat CLI**, belum masuk penjadwal otomatis
- Filter kata kunci negara (skema 4 tingkat) dan filter topik untuk feed berita umum
- Dedup berdasarkan hash judul + tanggal terbit
- Rate limiting: 1x crawl per hari per sumber, jeda 2-3 detik antar-request

### Stack AI/NLP

- **Ollama** (dijalankan sendiri di infrastruktur lokal, bukan API pihak ketiga). Riwayat perpindahan: Claude API (rencana awal) menjadi Gemini API (Siklus 1-2, terkendala kuota free tier) menjadi Ollama (sejak Agustus 2026).
- Model kecil (`qwen3:4b`) untuk filter relevansi & klasifikasi awal.
- Model lebih besar (`qwen3:8b`) untuk ekstraksi fakta & ringkasan final.
- Pipeline dua tahap: (1) ekstraksi fakta internal (what/who/when/where/why/how, tidak ditampilkan langsung ke user, dipakai untuk filtering/pencarian/evaluasi), (2) penyusunan `ringkasan_inti` (1-2 paragraf naratif, fokus inti dan signifikansi berita, bukan formulir 5W1H mekanis).
- **Sintesis mingguan per kategori** (Siklus 6, taksonomi diperbarui 24 September 2026): satu panggilan AI per kategori (hingga 6x — 3 matra + 3 kategori tambahan non-matra) untuk simpulan+saran kategori itu, lalu satu panggilan roll-up dari keenam simpulan untuk simpulan keseluruhan — bukan lagi satu panggilan tunggal atas sampel artikel terbaru mentah.
- **Lampiran PDF per topik unggulan** (28 September 2026): topik unggulan tiap matra dipilih murni lewat query+skor (bukan AI, bisa diaudit), lalu diisi lewat empat panggilan AI kecil berurutan per topik — Fakta, Kelebihan+Kekurangan, Perbandingan+Benefit (dibatasi ketat ke berita Indonesia yang sudah dikumpulkan sistem sendiri, jangan mengarang alutsista Indonesia), dan Kesimpulan+Saran.
- Waktu proses sekitar 60-63 detik per artikel. Tidak ada API key atau kuota, yang membatasi adalah waktu proses.

### Skema Database (ringkas, 10 tabel)

`users` (kolom `role` dengan constraint `pengguna`/`pengelola`/`admin`, plus `aktif` dan `dibuat_pada` sejak login wajib), `sumber`, `berita`, `berita_negara` (many-to-many, role pelaku/terlibat), `ringkasan_berita` (fakta internal + `ringkasan_inti`), `klasifikasi` (confidence_score, PLUS dua pasang kolom nullable saling eksklusif sejak 24 September 2026: `matra`/`matra_ai` — 3 nilai darat/laut/udara — dan `kategori_tambahan`/`kategori_tambahan_ai` — 3 nilai non-matra siber/lintas-matra/kebijakan-umum; tepat satu pasang terisi per baris, dijaga CHECK constraint di database), `entitas_alutsista`, `berita_entitas`, `negara`, `log_crawl`.

`laporan_mingguan` (dulu direncanakan, **sudah dibangun dan berjalan sejak Siklus 6**): satu baris per periode Senin-Minggu berdasarkan `tanggal_terbit`, berisi top alutsista terurut, ringkasan naratif, dan saran hasil sintesis AI keseluruhan, PLUS kolom `per_matra` (JSON, 3 matra) dan `per_kategori_tambahan` (JSON, 3 kategori non-matra, kolom baru 24 September 2026) berisi rincian jumlah berita, top alutsista, ringkasan, dan saran per kategori secara terpisah. Kolom `lampiran` (JSON, baru 28 September 2026) menampung isi PDF Nota Dinas: topik unggulan per matra beserta Fakta, Kelebihan, Kekurangan, Perbandingan dengan Alutsista Indonesia, Benefit, Kesimpulan, dan Saran.

### Panduan Visual & Bahasa

- **Bahasa antarmuka: Indonesia**, seluruh teks yang dibaca pengguna.
- **Tidak boleh ada lambang, nama, atau warna resmi institusi** di antarmuka mana pun. Nama dan tampilan bebas ditentukan selama tidak menyerupai identitas resmi institusi.
- Gaya visual saat ini: dashboard analitik profesional (neumorphism × minimalis), dark/light theme, tipografi rapi dan teknis, kesan sistem intelijen/monitoring. Ketiga halaman (Monitoring, Peta Berita, Tentang Data) dan panel Admin dibuat senada supaya terasa satu sistem. Skala huruf dinaikkan +2px merata pada Siklus 6 demi keterbacaan presentasi OJT (lihat bagian 3, persona utama).
- Terminologi yang harus konsisten di seluruh antarmuka: *matra* (bukan "domain") HANYA untuk darat/laut/udara — siber, lintas-matra, dan kebijakan-umum disebut *kategori tambahan*, tidak pernah *matra* (lihat bagian 8) —, *alutsista*, peran negara *pelaku* vs *terlibat*, dan *asal_input* (`crawler` atau `admin`).

### Deployment (rencana prototipe)

- Frontend: Vercel
- Backend + DB: Railway atau Render
- VPS kecil sebagai opsi jika scraping intensif diperlukan
- Catatan: pindah dari mesin pengembangan ke server lain hanya perlu mengarahkan `OLLAMA_HOST`, tidak perlu ubah kode.

---

## 7. Metrik Keberhasilan (KPI)

> **Catatan penting:** brief bagian 10 (metodologi evaluasi) sudah menjelaskan pendekatannya secara kualitatif, tapi belum ada target angka yang disepakati atau hasil evaluasi formal (sengaja dikeluarkan dari cakupan Siklus 6, lihat bagian 4). Tabel berikut adalah **draft usulan** yang diturunkan dari metodologi evaluasi di brief, bukan target final. Perlu dikoreksi/disahkan oleh pembimbing sebelum dipakai sebagai acuan penilaian OJT.

| Metrik | Metode pengukuran (dari brief) | Target usulan (draft) |
|---|---|---|
| Kualitas ringkasan AI | Rubrik kualitatif skala 1-5 atas 50-100 sampel ground truth, mencakup akurasi fakta, kelengkapan, dan kejelasan penyampaian signifikansi berita | Rata-rata skor rubrik minimal 4 dari 5 (usulan, belum disahkan) |
| Akurasi klasifikasi operasi | Confusion matrix (precision/recall) atas 3 matra (darat/laut/udara) dan 3 kategori tambahan non-matra (siber/lintas-matra/kebijakan-umum), dua pasang kolom terpisah di database sejak 24 September 2026 | Precision dan recall rata-rata minimal 80% (usulan, belum disahkan) |
| Presisi kata kunci negara baru | Lembar review manual 6 negara (Rusia, India, Qatar, Italia, Tiongkok, Australia), dihitung `review-kata-kunci --hitung` | Minimal 80% benar per negara (disepakati pengguna 21 Agustus 2026) — **belum bisa dinilai**, lembar belum diisi manusia |
| Cakupan sumber tervalidasi | Jumlah sumber dengan status pemeriksaan `robots.txt` terdokumentasi di halaman Tentang Data | Seluruh 11 sumber terdaftar punya status pemeriksaan terbaru (tercapai). 12 kandidat lain diperiksa dan ditolak atas dasar etika, tercatat beserta alasannya |
| Keseimbangan data antar negara | Distribusi jumlah berita (peran pelaku) per negara | Membaik: porsi Amerika Serikat turun proporsional dari ~69% menjadi ~50% dari total berita berperan pelaku (417 baris) seiring negara lain bertambah datanya. Ambang batas ideal belum ditentukan (usulan perlu didiskusikan) |
| Fondasi pengujian otomatis | Jumlah dan cakupan tes pytest atas fungsi murni pipeline | 82 tes lulus secara keseluruhan (termasuk 16 tes baru untuk fitur PDF lampiran mingguan, 28 September 2026), mengunci 2 regresi dari bug produksi nyata (tercapai) |
| Kesiapan presentasi OJT | Sistem dapat dipahami pembimbing/evaluator tanpa penjelasan lisan (definisi sukses jangka pendek di `PRODUCT.md`) | Kualitatif, diverifikasi lewat sesi simulasi presentasi sebelum jadwal resmi (belum dijadwalkan) |

---

## 8. Batasan & Asumsi

### Di luar cakupan (Out of Scope)

- **Bukan tool operasional resmi Pussiber.** Status proyek saat ini murni untuk kebutuhan OJT. Akses berlapis tiga peran sudah diimplementasikan (login wajib, 9 September 2026) karena dibutuhkan untuk aktor yang jelas di laporan, TAPI ini tidak berarti status OJT-vs-operasional sudah berubah — keamanan tingkat instansi sesungguhnya (audit trail, rotasi kunci, kebijakan kata sandi formal) tetap belum diputuskan dan di luar cakupan versi ini.
- **Tidak ada branding atau identitas institusi** di antarmuka mana pun.
- **Tidak ada akses ke data tertutup/rahasia.** Sistem murni OSINT, hanya mengagregasi informasi yang sudah dipublikasikan terbuka.
- **Tidak ada registrasi mandiri, verifikasi email, atau flow lupa password** untuk peran mana pun. Akun admin pertama dibuat lewat CLI; akun lain (peran apa pun) dibuat admin lewat halaman Kelola Akun, kata sandi direset lewat halaman yang sama.
- **Tidak ada catatan aktivitas (audit log)** siapa menambah/menyunting/menghapus berita dan kapan, di luar dua kolom yang sudah ada (`ditambahkan_oleh`, `dikoreksi_oleh`). Keputusan sadar demi menjaga cakupan saat login wajib diterapkan.
- **Tidak mereproduksi teks penuh berita**, hanya menyimpan `url_asli`, `nama_media`, `tanggal_akses`, dan ringkasan buatan AI, dengan link ke sumber asli.
- **Matra Antariksa dikeluarkan** dari cakupan. Matra doktrinal TNI hanya tiga: darat, laut, udara. Siber, lintas-matra, dan kebijakan-umum adalah kategori tambahan non-matra (dipisah dari matra 24 September 2026 — sebelumnya keduanya disamakan, kelemahan konseptual yang melemahkan ketepatan istilah di laporan). "Lintas-matra" sendiri direvisi maknanya di tanggal yang sama: dulu memuat dua arti sekaligus (operasi gabungan genuin ATAU berita kebijakan umum tanpa domain spesifik), sekarang "lintas-matra" khusus operasi/latihan gabungan genuin melibatkan >=2 angkatan, dan "kebijakan-umum" menampung sisanya.
- **Zoom/pan pada peta 2D** dan **virtualisasi daftar berita panjang** sengaja tidak dikerjakan di Siklus 6 (keputusan pengguna, demi kesederhanaan).
- **Testimoni, jumlah pengguna, tolok ukur kinerja, studi kasus, dan klaim institusi sudah memakai sistem ini tidak boleh dikarang** (prinsip produk dari `PRODUCT.md`).

### Asumsi

- Daftar 10 negara prototipe (AS, Prancis, Turki, Korea Selatan, Rusia, India, Qatar, Italia, Tiongkok, Australia) **divalidasi ulang 21 Agustus 2026 dan DIPERTAHANKAN** apa adanya (keputusan pengguna) walau Tiongkok, Italia (kini sudah membaik) dan Indonesia (masih nol) belum punya cakupan penuh sebagai pelaku — dicatat sebagai temuan validasi, bukan alasan mengganti daftar.
- Rentang data utama untuk volume/heatmap adalah Januari 2025 sampai hari ini, tapi rentang Januari 2025 penuh **belum tercapai** karena GDELT (jalur utama untuk data historis) tetap rentan batas laju untuk sapuan besar walau sudah tidak diblokir keras.
- Evaluasi formal (rubrik kualitas ringkasan + confusion matrix klasifikasi) **belum dikerjakan**, sengaja dikeluarkan dari cakupan Siklus 6, jadi belum ada angka akurasi yang bisa diklaim di laporan OJT.
- Kata kunci untuk 6 negara yang ditambahkan di Siklus 4 (Rusia, India, Qatar, Italia, Tiongkok, Australia) sudah lolos regresi otomatis, dan lembar review manualnya sudah dibuat (Siklus 6), tapi **belum melewati penilaian manusia** — kolom `benar`/`catatan` masih kosong seluruhnya.

### Risiko

- **Sumber terblokir untuk crawler AI.** Tiga dari empat media Indonesia yang diperiksa (Antara, Tempo, Republika) memblokir `claudebot`, sehingga liputan Indonesia atas pertahanannya sendiri hampir seluruhnya tertutup bagi crawler otomatis. Input manual admin jadi satu-satunya jalur untuk sumber-sumber ini, bukan fitur cadangan. Ini turut menjelaskan kenapa Indonesia masih nol berita sebagai pelaku.
- **Ketergantungan pada Ollama lokal.** Pemrosesan AI menuntut server Ollama hidup di mesin yang sama, sekitar 60-63 detik per artikel. Tidak ada kuota API, tapi waktu proses jadi faktor pembatas volume harian.
- **Keterbatasan laju GDELT, sifatnya berubah.** DOC API tidak lagi diblokir keras seperti 20 Agustus 2026, tapi terbukti masih sangat rentan batas laju untuk sapuan rutin (kena batas lagi setelah 2 kueri pada pengujian terakhir). Jalur GKG/CSV alternatif sudah dibangun dan bebas rate-limit, tapi belum otomatis di penjadwal — sapuan data historis (Januari 2025) tetap bergantung campur tangan manual untuk saat ini.
- **Ketidakseimbangan volume antar negara, membaik tapi belum tuntas.** Amerika Serikat masih mendominasi (~50% dari berita berperan pelaku, turun dari ~69%), dan Qatar/Tiongkok/Italia/Indonesia masih jauh di bawah negara lain. Tanpa kurasi sumber aktif berkelanjutan, negara dengan media berbahasa Inggris yang lebih mudah di-crawl bisa terus mendominasi data.
- **Presisi kata kunci 6 negara baru belum divalidasi manusia.** Regresi otomatis hanya membuktikan kata kunci tidak berubah/rusak, bukan bahwa pencocokannya benar terhadap data nyata. Lembar review sudah siap tapi menunggu pengisian.
- **Status OJT-vs-operasional belum diputuskan.** Keputusan ini akan mengubah kebutuhan akses, multi-pengguna, dan keamanan secara signifikan, jadi keputusan desain saat ini (single-admin, tanpa registrasi) bisa perlu dirombak jika status berubah.
