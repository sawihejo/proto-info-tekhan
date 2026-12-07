# Ringkasan Tampilan Website — Dashboard Berita Teknologi Pertahanan

Dokumen ini menjelaskan apa saja yang sudah ada di website sekarang, sebagai
bahan diskusi untuk desain ulang tampilan. Seluruh halaman mensyaratkan
login (lihat bagian 4) dan menampilkan data nyata, bukan contoh/dummy.

---

## 1. Halaman Monitoring (`/`)

Halaman pertama yang dilihat setelah login. Isinya:

- **Panel ringkasan mingguan**: simpulan naratif hasil sintesis AI, saran
  pemantauan, tren volume berita 12 minggu terakhir (grafik), dan ranking
  alutsista yang paling sering disebut.
- **Pemilih matra**: satu baris pilihan darat/laut/udara/siber/lintas-matra.
  Memilih salah satu mengubah simpulan, saran, ranking, DAN daftar artikel
  minggu berjalan di bawahnya secara bersamaan.
- **Pemilih periode arsip**: dropdown untuk melihat laporan mingguan minggu
  lalu (catatan muncul kalau daftar artikel tidak ikut berubah mengikuti
  arsip — daftar artikel selalu merujuk minggu terbaru).
- **Daftar "Berita minggu ini"**: klik satu artikel membuka sumber aslinya
  di tab baru.

## 2. Halaman Peta Berita (`/peta-berita`)

Halaman eksplorasi data lengkap. Isinya:

- **Peta dunia 2D interaktif** (bukan globe 3D): menampilkan penanda/heatmap
  warna di negara-negara yang punya berita. Mengarahkan kursor ke satu
  negara menyorotnya; mengklik mengunci fokus dan menyaring daftar berita
  di sampingnya untuk negara itu. Peta ini statis (tanpa zoom/pan).
- **Kotak-kotak penyaring (filter)**: negara, matra (darat/laut/udara/siber/
  lintas-matra), bentuk kerja sama (latihan bersama, pengadaan alutsista,
  perjanjian pertahanan, pengembangan domestik, lainnya), dan rentang
  tanggal.
- **Daftar berita** berbentuk kartu: judul, nama media sumber, tanggal
  terbit, label matra.
- **Panel ringkasan berita**: klik satu berita menampilkan ringkasan inti
  (dibuat AI) di panel yang sama tanpa pindah halaman.
- **Tiga grafik statistik**: jumlah berita per negara, per matra, dan tren
  mingguan per negara.

## 3. Halaman Tentang Data (`/tentang-data`)

Halaman transparansi sumber data. Isinya:

- **Statistik ringkas**: total berita, kapan terakhir sistem mengambil data
  baru, dan angka cakupan lain.
- **Tabel daftar media sumber**: nama media, negara asal, tingkat
  kredibilitas, kapan terakhir diperiksa apakah situsnya boleh diambil
  datanya secara otomatis, dan jumlah berita yang sudah diambil dari media
  itu.
- **Penjelasan aturan pengambilan data**: bagaimana sistem mengambil data
  secara sopan dan sesuai etika (menghormati `robots.txt`, tidak membebani
  server sumber).
- **Catatan media yang sengaja tidak dipakai**: media yang dikecualikan
  beserta alasannya (teknis maupun etika), ditampilkan terbuka.

## 4. Login & Akses Berbasis Peran (`/masuk`)

Seluruh halaman di atas mensyaratkan akun — bukan hanya panel admin. Tiga
peran, dibedakan sampai ke lapisan API (bukan cuma tampilan):

- **Pengguna**: baca saja (Monitoring, Peta Berita, Tentang Data).
- **Pengelola**: semua hak Pengguna, plus tambah/sunting/proses ulang
  berita lewat panel admin.
- **Admin**: semua hak Pengelola, plus hapus berita permanen dan kelola
  akun.

## 5. Panel Admin (`/admin`, peran Pengelola & Admin)

Halaman khusus pengelola sistem, dengan alur:

- **Form tambah berita manual**: untuk sumber yang tidak bisa diambil
  otomatis (mis. media yang memblokir crawler).
- **Daftar berita yang bisa disunting**; dihapus permanen hanya oleh
  peran Admin.
- **Antrean pemrosesan AI**: status tiap berita (berhasil, sedang berjalan,
  atau gagal), dengan tombol proses ulang untuk yang gagal.

## 6. Kelola Akun (`/admin/akun`, peran Admin saja)

- Tambah akun baru (username, password, pilih peran).
- Ubah peran atau nonaktifkan akun lain kapan saja (akun sendiri tidak bisa
  dinonaktifkan/diturunkan perannya sendiri).
- Reset kata sandi akun lain.

---

## Gaya visual

Dashboard analitik profesional (neumorphism × minimalis): dark/light theme,
tipografi rapi dan teknis, kesan sistem intelijen/monitoring. Kelima halaman
di atas dibuat senada supaya terasa satu sistem, bukan potongan-potongan
yang berbeda gaya.

## Catatan tambahan

Seluruh fitur di atas **sudah bisa dipakai sungguhan** — bukan sekadar
contoh atau tampilan kosong. Data berita, proses AI, laporan mingguan, dan
panel admin semuanya sudah tersambung dan berfungsi nyata.
