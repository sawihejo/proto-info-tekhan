# Analisis Kebutuhan — Web-Berita_TekMil

> Disusun untuk jadi acuan kerja sesi berikutnya (rencana lanjut pakai Opus).
> Konteks lengkap ada di `RECAP-PROJECT.md`. Dokumen ini fokus ke **apa yang
> perlu dikerjakan**, bukan riwayat.

---

## Ringkasan temuan

Tiga sub-proyek (AI, backend, frontend) masing-masing sudah **jalan sendiri**,
tapi **belum pernah tersambung jadi satu alur nyata**. Belum ada satu demo
utuh yang bisa ditunjukkan: crawl otomatis → AI meringkas → tampil di
dashboard. Itu adalah kesenjangan tunggal terbesar saat ini — lebih penting
daripada menyempurnakan bagian mana pun secara terpisah.

Analisis di bawah dibagi per area, urut prioritas.

---

## A. Integrasi (prioritas tertinggi — belum ada sama sekali)

Ini bukan "perbaikan", ini **pekerjaan yang belum dimulai**.

1. **Endpoint API backend belum diverifikasi ada/berfungsi untuk dikonsumsi
   frontend.** Perlu dicek: apakah FastAPI sudah punya route
   `GET /berita` (dengan filter tanggal/matra/negara), `GET /berita/{id}`,
   dan `GET /negara` yang bentuk responsnya cocok dengan `lib/types.ts` di
   frontend? Kalau belum ada, ini pekerjaan baru, bukan sambungan.
2. **Frontend masih 100% membaca `lib/mock-data.ts`.** Perlu lapisan fetch
   (`lib/api.ts` atau semacamnya) yang menggantikan `PenyediaData` yang
   sekarang membaca mock, menjadi memanggil backend. Ini item #4 yang
   sengaja ditunda user — sekarang saatnya, karena AI (prasyaratnya) sudah
   stabil.
3. **CORS & environment wiring** — frontend (Vercel-style, port 3000) perlu
   diizinkan memanggil backend (port 8000-an) dalam dev; perlu `NEXT_PUBLIC_API_URL`
   atau setara.
4. **Volume data uji terlalu kecil untuk demo meyakinkan.** Backend baru
   diuji dengan 5 artikel. Sebelum disambungkan ke frontend, database perlu
   diisi lebih banyak (idealnya puluhan artikel lintas beberapa negara/matra)
   supaya globe/heatmap/chart terlihat bermakna, bukan kosong/nyaris kosong.

## B. AI (Iterasi 1) — stabil, dua utang tersisa

1. **Kelengkapan detail teknis lemah.** Pada artikel spesifikasi alutsista,
   hanya 3-4 dari 8 angka spesifikasi termuat di ringkasan akhir. Ini
   pekerjaan prompt (`SYSTEM_RINGKASAN`), bukan ganti model — perlu instruksi
   eksplisit soal mempertahankan angka spesifikasi, mirip pola aturan WAJIB
   yang sudah ada untuk atribusi.
2. **Skor rubrik formal belum diisi untuk konfigurasi final** (`qwen3:4b`+
   `qwen3:8b`). File `hasil_evaluasi.csv` sudah terisi otomatis (kolom
   metadata + hasil AI) tapi kolom skor (akurasi_fakta, kelengkapan, dst.)
   masih kosong — perlu dinilai manual sesuai `rubrik.md`. Ini data yang
   dibutuhkan untuk laporan skripsi (brief §10).
3. **`PERCOBAAN_MAKS=3` di `pipeline.py` belum divalidasi cukup.** Pernah
   terjadi 3 kegagalan validasi beruntun dengan `qwen3:4b`. Belum diketahui
   apakah ini juga terjadi dengan `qwen3:8b` pada volume lebih besar — baru
   teruji 5 artikel.

## C. Backend & Crawler (Iterasi 2) — jalan, tapi sempit

1. **Cakupan sumber RSS masih sangat terbatas** (belum diverifikasi berapa
   sumber aktif sekarang) — brief §2 minta RSS resmi, GDELT API, media
   spesialis (Janes, Defense News, The Diplomat, Naval News). GDELT belum
   diintegrasikan sama sekali.
2. **Belum ada penjadwalan otomatis.** `APScheduler` disebut di brief §5
   tapi crawler masih dijalankan manual lewat CLI (`jalankan_crawler.py`).
   Untuk demo "berjalan sendiri", ini perlu ada.
3. **Cakupan negara/matra belum diperluas** — ini persis lingkup Iterasi 4
   di backlog asli (brief §12), belum disentuh.
4. **Endpoint REST API untuk dikonsumsi frontend** — lihat poin A.1 di atas.
   Perlu audit: sejauh mana `backend/app/` sudah py routes selain
   crawler CLI.

## D. Frontend (Iterasi 3) — visual selesai, data belum

1. **Item #4 (data dummy → data nyata)** — lihat poin A.2. Ini satu-satunya
   item revisi yang belum selesai dari 4 yang diminta user sebelumnya.
2. **Fitur admin/login** — masih di-hold sesuai instruksi eksplisit user,
   tidak masuk rencana kerja kecuali ada instruksi baru.
3. **Halaman "Tentang Data"** (brief §4, §8) — perlu dicek apakah sudah ada
   dan sudah mencerminkan sumber data real (bukan dummy) begitu integrasi
   selesai — termasuk disclaimer AI-generated content dan tanggal crawl
   terakhir.

## E. Dokumentasi & evaluasi (untuk laporan skripsi)

1. Rubrik evaluasi Iterasi 1 perlu diisi (lihat B.2).
2. Belum ada confusion matrix untuk klasifikasi matra (brief §10) — perlu
   sampel bertanda tangan (ground truth) untuk dibandingkan dengan hasil AI.
3. `AI/README.md` dan `RECAP-PROJECT.md` sudah relatif mutakhir; setelah
   integrasi selesai, `backend/README.md` dan `frontend/README.md` perlu
   diperiksa masih sinkron dengan kondisi terbaru.

---

## Urutan kerja yang disarankan (ringkas)

1. **Audit backend API** — pastikan endpoint yang dibutuhkan frontend ada,
   atau bangun yang belum ada. *(prasyarat untuk semua langkah setelah ini)*
2. **Perbesar volume data** — jalankan crawler lebih luas (lebih banyak
   sumber/hari) supaya ada cukup data nyata untuk ditampilkan.
3. **Sambungkan frontend ke backend** — ganti `PenyediaData` dari mock ke
   fetch API nyata. Ini menyelesaikan item #4 yang tertunda.
4. **Verifikasi demo end-to-end** — jalankan alur penuh, screenshot/uji
   visual, siapkan untuk review checkpoint ke atasan Pussiber.
5. **Baru setelah itu**: perbaikan kualitas (kelengkapan detail teknis di
   prompt, pengisian rubrik formal, perluasan cakupan negara/matra,
   penjadwalan otomatis) — semuanya penting, tapi tidak menghalangi demo
   pertama yang utuh.

---

**Status: siap dilanjutkan.** Tidak ada kode yang diubah dalam analisis ini —
murni pemetaan kebutuhan berdasarkan kondisi aktual repo saat ini.
