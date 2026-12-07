# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

**Utama (sekarang):** pembimbing lapangan dan tim evaluasi OJT (On the Job
Training). Konteksnya sesi presentasi sekali-dua kali, berdurasi pendek, dan
sebagian penilaian terjadi saat layar dilihat tanpa penjelasan lisan yang
menyertainya. Mereka bukan pemakai berulang dan tidak punya waktu mempelajari
antarmuka.

**Dituju (belum aktif):** analis Pussiber yang memantau perkembangan teknologi
pertahanan negara mitra secara rutin. Kebutuhan mereka berbeda — kecepatan
baca, konsistensi, dan kepadatan informasi untuk kunjungan berulang.

**Peran teknis** (brief bagian 9): `viewer` publik read-only tanpa akun, dan
`admin` tunggal lewat login JWT. Tidak ada registrasi mandiri, verifikasi
email, atau pemulihan kata sandi di prototipe.

## Product Purpose

Mengumpulkan, meringkas dengan AI, dan memvisualisasikan berita teknologi
pertahanan dari Indonesia dan 10 negara mitra kerja sama militernya.

Sukses jangka pendek: pembimbing/evaluator OJT dapat memahami sebaran dan isi data tanpa
dijelaskan, dan dapat memverifikasi bahwa datanya nyata. Sukses jangka
panjang: analis dapat memantau perkembangan tanpa membaca setiap artikel utuh.

## Positioning

Tiga hal yang tidak bisa disalin apa adanya oleh agregator berita sejenis:

1. **Pipeline AI berjalan lokal.** Teks berita tidak pernah keluar dari mesin
   yang menjalankannya — pertimbangan yang bobotnya berbeda kalau sistem ini
   dipakai instansi.
2. **Kepatuhan yang ditampilkan, bukan diklaim.** Sumber yang memblokir
   perayap AI ditolak walau secara teknis bisa diambil, dan alasan penolakan
   tiap sumber ditampilkan terbuka di halaman Tentang Data.
3. **Ambang inklusi yang sempit.** Berita harus menyebut entitas konkret —
   nama sistem senjata, spesifikasi teknis, atau nilai kontrak. Bukan berita
   diplomatik yang kebetulan menyebut nama negara.

## Operating Context

- **Crawler otomatis 1x per hari**, ditegakkan lewat catatan eksekusi di basis
  data, bukan oleh jadwalnya. Ingest 06:00, pemrosesan AI 07:00, sapuan GDELT
  mingguan.
- **Input manual admin** adalah jalur resmi untuk sumber yang tidak boleh
  di-crawl (Janes, The Diplomat, IDRW, dan mayoritas media Indonesia).
  Bukan fitur cadangan — untuk sebagian sumber inilah satu-satunya jalan.
- **Rentang data:** Januari 2025 sampai hari ini untuk volume/heatmap; filter
  bawaan tampilan 1 Januari 2026 sampai hari ini, dapat digeser pengguna.
- **Taksonomi tetap:** 4 matra (darat, laut, udara, siber — antariksa
  dikeluarkan dari cakupan) dan 3 bentuk kerja sama (latihan bersama,
  pengadaan/transfer alutsista, perjanjian kerja sama teknis).

## Capabilities and Constraints

**Sudah berjalan:** 11 negara berkata kunci, 11 sumber terdaftar, 68 berita
nyata di basis data, panel admin fungsional dengan antrean AI, penjadwal
harian, halaman transparansi yang datanya diambil dari basis data.

**Batasan teknis:** pemrosesan AI menuntut Ollama hidup di mesin yang sama
(qwen3:4b untuk klasifikasi, qwen3:8b untuk ringkasan), sekitar 63 detik per
artikel. Tidak ada API key, tidak ada kuota — yang membatasi adalah waktu.

**Terminologi yang harus konsisten:** *matra* (bukan "domain"), *alutsista*,
peran negara *pelaku* vs *terlibat*, dan *asal_input* (`crawler` atau `admin`).

**Belum diputuskan:** apakah proyek ini akan diarahkan menjadi alat
operasional Pussiber. Brief bagian 14 masih membukanya, dan jawabannya akan
mengubah kebutuhan akses, multi-pengguna, dan keamanan.

**Belum tercapai:** rentang Januari 2025 (sapuan GDELT terhalang blokir laju
pihak ketiga), dan evaluasi formal brief bagian 10.

## Brand Commitments

- **Lambang, nama, dan warna resmi institusi tidak boleh dicantumkan.**
  Statusnya laporan OJT (On the Job Training), bukan produk resmi institusi.
  Saat ini tidak ada penyebutan institusi di antarmuka mana pun, dan itu
  harus tetap begitu.
- **Bahasa antarmuka: Indonesia.** Seluruh teks yang dibaca pengguna.
- Belum ada logo atau identitas visual yang mengikat. Nama dan tampilan
  bebas ditentukan selama tidak menyerupai identitas resmi institusi.

## Evidence on Hand

**Nyata dan dapat ditunjukkan:**
- 68 berita di basis data — 62 selesai diringkas AI, 6 dilewati karena dinilai
  tidak relevan. Tujuh negara sudah muncul sebagai pelaku.
- Daftar sumber beserta jejak pemeriksaan `robots.txt` per sumber, tampil di
  halaman `/tentang-data` langsung dari basis data.
- Catatan siklus prototipe berisi bukti pengujian: `lainnya/CATATAN-SIKLUS-2.md`,
  `lainnya/CATATAN-SIKLUS-4.md`.

**Tidak ada, dan tidak boleh dikarang:** testimoni, jumlah pengguna, tolok
ukur kinerja, studi kasus, klaim bahwa institusi sudah memakainya, dan skor
rubrik evaluasi AI (brief bagian 10 belum dikerjakan).

## Product Principles

1. **Kejujuran data mengalahkan kesan lengkap.** Sumber dengan nol berita
   tetap ditampilkan apa adanya. Angka yang memalukan lebih berguna daripada
   angka yang rapi.
2. **Keputusan etis ditampilkan, bukan disimpan diam-diam.** Sumber yang
   ditolak dan alasannya adalah bagian dari produk, bukan catatan internal.
3. **Satu baris berita berarti teks penuhnya ada.** Metadata tanpa teks tidak
   pernah disimpan sebagai berita — ringkasan atas teks setengah terbaca wajar
   tapi dikarang, dan kegagalannya tidak terlihat sampai dibandingkan dengan
   aslinya.
4. **Koreksi manusia tidak boleh terhapus proses otomatis.** Label yang sudah
   diperbaiki admin bertahan, dan tebakan AI aslinya tetap tersimpan
   berdampingan sebagai bukti evaluasi.
5. **Meyakinkan saat demo tanpa mengorbankan pemakaian berulang.** Pengguna
   sekarang dan pengguna yang dituju berbeda kebutuhan; yang pertama tidak
   boleh dilayani dengan cara yang menyulitkan yang kedua.
