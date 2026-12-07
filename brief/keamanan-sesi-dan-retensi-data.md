# Brief: Keamanan Sesi & Retensi Data

Hasil brainstorming 29 September 2026. Status per topik: **Sesi login (A+B+C — diimplementasikan 29 September 2026)**, **Retensi data (arsip bertingkat — diimplementasikan 29 September 2026 dengan default 12 bulan; dua poin kebijakan di bagian 2.4 masih posisi default, lihat catatan di sana)**.

Dokumen ini acuan untuk sidang dan untuk implementasi berikutnya.

## Konteks

Dua pertanyaan awal:
1. Sesi login tetap tersimpan selama web masih diakses (bahkan setelah browser ditutup). Apakah perlu diubah untuk tiga aktor (pengguna, pengelola, admin)?
2. Crawler berjalan tiap hari — apakah teks berita disimpan selamanya, dan apakah perlu penghapusan otomatis?

---

## 1. Sesi login

### 1.1 Kondisi sekarang (dari kode)

| Aspek | Perilaku saat ini | Lokasi |
|---|---|---|
| Token | JWT HS256, umur **12 jam**, berisi `sub`, `username`, `role`, `exp` | [backend/app/auth.py:32-83](backend/app/auth.py#L32-L83) |
| Cookie | `httpOnly`, `SameSite=lax`, `secure` di produksi, **`maxAge` 12 jam** (persisten) | [frontend/src/app/api/sesi/route.ts:61-67](frontend/src/app/api/sesi/route.ts#L61-L67) |
| Validasi | Tiap request, user diambil ulang dari DB; akun nonaktif langsung ditolak | [backend/app/auth.py:86-120](backend/app/auth.py#L86-L120) |
| Perpanjangan | `/api/auth/saya` membuat token baru tiap navigasi, **tapi frontend membuangnya** (cookie tidak pernah diperbarui) | [backend/app/routers/auth.py:43-58](backend/app/routers/auth.py#L43-L58), [frontend/src/lib/sesi-server.ts:48-67](frontend/src/lib/sesi-server.ts#L48-L67) |
| Logout | Hanya menghapus cookie di browser; token itu sendiri tetap sah sampai `exp` | [frontend/src/app/api/sesi/route.ts:71-75](frontend/src/app/api/sesi/route.ts#L71-L75) |
| Percobaan login | Tidak ada batas percobaan / penguncian | [backend/app/routers/auth.py:22-40](backend/app/routers/auth.py#L22-L40) |
| Password | Minimal 8 karakter, tanpa aturan lain | `backend/app/schemas.py:363` |
| Beda per peran | Tidak ada — admin dan pengguna mendapat sesi yang sama persis | |

Karena cookie diberi `maxAge`, ia jadi cookie persisten: menutup browser tidak mengakhiri sesi. Sesi berakhir tepat 12 jam setelah login, tanpa peduli aktif atau tidak. Di komputer bersama, siapa pun yang membuka browser yang sama dalam 12 jam itu langsung masuk sebagai akun terakhir — termasuk admin.

### 1.2 Keputusan (disetujui 29 September 2026)

Dikerjakan sekarang: **A (batas waktu berbeda per peran) + B (pencabutan token di server) + C (batas percobaan login)**. D (kebijakan password) dan E (audit log) ditunda — tidak dikerjakan di iterasi ini.

**A. Batas waktu per peran (idle + absolut):**

| Peran | Idle timeout (tidak aktif) | Batas absolut (sejak login) | Cookie |
|---|---|---|---|
| pengguna | 8 jam | 12 jam | persisten boleh |
| pengelola | 2 jam | 8 jam | cookie sesi (hilang saat browser ditutup) |
| admin | 30 menit | 4 jam | cookie sesi |

Tanpa opsi "Ingat saya" — tidak diperlukan untuk sekarang.

Cara kerja: token diberi umur = idle timeout peran, plus klaim `awal` (waktu login pertama). Tiap navigasi, token baru dari `/api/auth/saya` **disimpan ulang** ke cookie (memperbaiki perpanjangan yang saat ini terbuang), selama `sekarang - awal` belum melewati batas absolut. Aktif terus = tetap masuk; ditinggal = otomatis keluar.

Catatan: cookie sesi tidak 100% andal karena fitur restore tabs browser bisa memulihkannya — idle timeout tetap pengaman utama, cookie sesi cuma lapisan tambahan.

**B. Pencabutan token di server.** Tambah kolom `users.versi_token` (integer), dimasukkan ke klaim JWT. `pengguna_saat_ini` sudah membaca user dari DB tiap request, jadi tinggal dibandingkan tanpa biaya query tambahan. Angka dinaikkan saat:
- logout (token lama langsung mati, bukan cuma cookie dihapus di browser),
- password diganti, atau akun dinonaktifkan/diubah perannya oleh admin,
- tombol "Keluar dari semua perangkat".

**C. Batas percobaan login.** 5 kali gagal per username dalam 15 menit, lalu tunda 15 menit. Pesan tetap generik ("Username atau password salah") agar tidak membocorkan username mana yang terdaftar. Disimpan di tabel kecil `percobaan_login` (bukan memori proses — backend bisa di-restart).

### 1.3 Ditunda (bukan dikerjakan sekarang)

- **D. Kebijakan password lebih ketat** (panjang minimum lebih besar, `wajib_ganti_password` untuk akun baru/reset).
- **E. Log aktivitas (audit log).** PRD sudah mencatat ini sengaja belum ada ([brief/PRD.md:265](brief/PRD.md#L265)). Relevan kalau status proyek naik dari OJT ke operasional.

### 1.4 Status: sudah diimplementasikan (29 September 2026)

File yang diubah/ditambah:
- `backend/app/models.py` — kolom `users.versi_token`, tabel baru `percobaan_login`.
- `backend/app/auth.py` — `IDLE_TIMEOUT_JAM`/`BATAS_ABSOLUT_JAM` per peran, `buat_token()` menghitung `exp` dari yang lebih dulu tercapai, `_verifikasi()`/`sesi_saat_ini()` mencocokkan `versi_token`.
- `backend/app/routers/auth.py` — batas percobaan login (tabel `percobaan_login`, 5x gagal/15 menit → 429), endpoint baru `POST /api/auth/logout` (menaikkan `versi_token`), `GET /api/auth/saya` membawa `awal` sesi apa adanya saat memperpanjang token.
- `backend/app/routers/akun.py` — `PATCH /api/akun/{id}` menaikkan `versi_token` saat password diganti, akun dinonaktifkan, atau peran diturunkan.
- `backend/app/migrasi_sesi.py` — migrasi manual (idempotent) untuk database yang sudah ada sebelum perubahan ini; jalankan `python -m app.migrasi_sesi`.
- `frontend/src/lib/sesi-server.ts` — `pasangCookieSesi()`: cookie persisten hanya untuk peran `pengguna`, `maxAge` dihitung dari `kedaluwarsa` yang dikembalikan backend (bukan angka tetap lagi).
- `frontend/src/app/api/sesi/route.ts` — POST pakai `pasangCookieSesi()`; DELETE (logout) memanggil `POST /api/auth/logout` di backend sebelum menghapus cookie.
- `frontend/src/app/api/sesi/perpanjang/route.ts` (baru) — dipanggil dari klien untuk benar-benar menyimpan ulang token hasil perpanjangan (Server Component tidak boleh menulis cookie, jadi ini titik yang melakukannya).
- `frontend/src/lib/sesi.tsx` — `PenyediaSesi` memanggil `/api/sesi/perpanjang` saat mount dan tiap 5 menit selama tab terbuka.
- `frontend/src/app/masuk/page.tsx` — teks penjelasan cookie diperbarui (tidak lagi menyebut angka 12 jam tetap).

Belum dikerjakan (D dan E, ditunda sesuai keputusan): kebijakan password lebih ketat, audit log.

**Perlu dijalankan sebelum deploy ke database yang sudah ada:** `python -m app.migrasi_sesi` (lihat `backend/README.md`).

### 1.5 Verifikasi

Tes pytest baru di `backend/tests/test_auth_peran.py` (7 tes baru, total 89 tes backend lulus): token yang login-nya sudah lewat batas absolut ditolak walau baru dibuat ulang; `/api/auth/saya` memotong `exp` token baru ke sisa batas absolut, bukan idle timeout penuh; token lama ditolak setelah `POST /api/auth/logout`; token lama ditolak setelah password akun diganti admin lewat `/api/akun`; percobaan login ke-6 dalam 15 menit ditolak (429) walau passwordnya benar.

Belum diuji manual di browser sungguhan (perlu `python -m app.migrasi_sesi` dijalankan dulu di database pengembangan): login tiap peran, biarkan tab terbuka >5 menit tanpa navigasi lalu navigasi lagi (harus tetap masuk berkat perpanjangan otomatis); diamkan admin >30 menit lalu navigasi (harus diarahkan ke `/masuk`); tutup-buka browser untuk peran pengelola/admin (harus minta login lagi, beda dari peran pengguna).

---

## 2. Retensi data (penyimpanan teks berita)

### 2.1 Kondisi sekarang

- Semua data disimpan **selamanya**; belum ada mekanisme penghapusan sama sekali.
- Kolom terbesar: `berita.teks_mentah` (teks penuh artikel). Lihat [backend/app/models.py:151-197](backend/app/models.py#L151-L197).
- `kandidat_berita` (petunjuk GDELT, hanya judul+URL) paling cepat bertambah jumlah barisnya, tapi tiap barisnya kecil.
- `log_crawl` dan `laporan_mingguan` sangat kecil (puluhan baris per bulan).
- PDF Nota Dinas **tidak disimpan** — dirender ulang saat diunduh, tidak memakan ruang.

### 2.2 Seberapa besar sebenarnya? (perkiraan, perlu diukur di database nyata)

| Skenario berita masuk | Per tahun | 5 tahun |
|---|---|---|
| 30 / hari | ~11 ribu berita, ~60-100 MB | ~0,5 GB |
| 100 / hari | ~36 ribu berita, ~200-300 MB | ~1,5 GB |
| 300 / hari | ~110 ribu berita, ~0,6-1 GB | ~4-5 GB |

Batas atas alami: pemrosesan AI ~60 detik per artikel ([brief/PRD.md:217](brief/PRD.md#L217)), jadi volume tinggi pun tertahan di sana.

**Kesimpulan: kapasitas bukan masalah mendesak.** Bahkan skenario terberat masih muat nyaman di server kecil selama bertahun-tahun. Cek ukuran pasti dengan:

```sql
SELECT relname, pg_size_pretty(pg_total_relation_size(relid))
FROM pg_catalog.pg_statio_user_tables ORDER BY pg_total_relation_size(relid) DESC;
```

Retensi tetap layak dibuat, bukan karena kapasitas mendesak, tapi karena: (1) menyimpan teks penuh artikel media lain selamanya lebih sulit dipertanggungjawabkan dibanding menyimpan ringkasan dan tautan, (2) ukuran backup ikut membengkak, (3) kebersihan data — berita yang ditolak filter dan kandidat GDELT basi tidak punya nilai jangka panjang.

### 2.3 Arah yang disetujui: arsip bertingkat, bukan hapus total

Menghapus baris berita setelah setahun akan **merusak** statistik tren, peta, dan laporan mingguan lama. Yang tepat: **kosongkan teks penuhnya saja, pertahankan jejaknya.**

| Data | Aturan |
|---|---|
| Berita relevan, umur < 12 bulan | Utuh |
| Berita relevan, umur > 12 bulan | `teks_mentah` dikosongkan. Judul, URL, tanggal, ringkasan, klasifikasi, negara, alutsista **tetap**. Teks asli selalu bisa dibuka lewat URL sumber |
| Berita yang pernah dikoreksi manusia (`dikoreksi_oleh` terisi) | Teks **tidak** dikosongkan — ini data evaluasi (confusion matrix) |
| Berita tidak relevan (`relevan = false`) atau `status_ai = gagal` | Teks dikosongkan setelah 90 hari; barisnya tetap untuk audit "kenapa berita ini tidak tampil" |
| `kandidat_berita` berstatus ditolak/duplikat | Dihapus setelah 90 hari |
| `kandidat_berita` berstatus baru, tidak pernah dipromosikan | Dihapus setelah 180 hari |
| `log_crawl` | Dihapus setelah 2 tahun (bukti kepatuhan cukup) |
| `laporan_mingguan` | Disimpan selamanya (kecil, dan ini produk akhirnya) |

**Mekanisme:**
- Perintah baru `python jalankan_crawler.py retensi`, default hanya melaporkan apa yang akan dikosongkan/dihapus tanpa mengubah apa pun; `--terapkan` benar-benar menulis (pola yang sudah ada di `sinkron-negara`/`perbaiki-pelaku`).
- Dijadwalkan mingguan di scheduler yang sudah ada ([backend/crawler/scheduler.py:163-190](backend/crawler/scheduler.py#L163-L190)), hasilnya dicatat ke `log_crawl` seperti job lain.

**Hal teknis yang wajib dijaga saat implementasi:**
- `teks_mentah` dibuat nullable + kolom baru `teks_diarsipkan_pada`.
- Endpoint `POST /api/admin/berita/{id}/proses-ulang` **harus menolak** berita yang teksnya sudah diarsipkan — kalau tidak, AI akan meringkas teks kosong dan menyimpan ringkasan karangan (risiko sama persis dengan yang sudah dicatat di docstring `KandidatBerita`, [backend/app/models.py:357-379](backend/app/models.py#L357-L379)).
- Detail berita di frontend menampilkan keterangan "Teks asli diarsipkan, buka sumber" bila teks kosong.
- Halaman "Tentang Data" menyebutkan kebijakan retensi ini secara terbuka (sejalan dengan prinsip kejujuran data di PRODUCT.md).
- Autovacuum PostgreSQL cukup; tidak perlu `VACUUM FULL` terjadwal.

### 2.4 Dua poin masih terbuka — jawaban sementara untuk sidang

Anda menyatakan belum berani menjawab dua hal ini. Karena keduanya bukan sesuatu yang bisa dipastikan lewat kode, berikut posisi default yang aman untuk dipakai di sidang — bisa disesuaikan begitu ada arahan lebih pasti dari pembimbing.

**Poin 2 — Perlu ekspor arsip (.jsonl.gz) sebelum teks dikosongkan, atau cukup mengandalkan URL sumber?**

Rekomendasi: **ya, tetap diekspor.** Alasannya murni teknis, bukan kebijakan: biayanya kecil (satu file terkompresi per bulan, ukurannya kecil dibanding total database — lihat tabel 2.2), sepenuhnya reversibel, dan menghindari risiko link rot (URL sumber bisa mati atau artikelnya dihapus/diubah media aslinya, sementara data OSINT justru butuh bukti yang tidak berubah). Ini juga jawaban yang aman disampaikan di sidang: "kami tidak membuang data, kami mengarsipkannya dan tetap bisa dipulihkan."

**Poin 3 — Apakah ada ketentuan instansi (Pussiber) soal masa simpan data yang harus diikuti?**

Ini pertanyaan yang jawabannya di luar kode dan di luar cakupan proyek versi ini — PRD sendiri sudah menyatakan status OJT-vs-operasional belum diputuskan, dan "keamanan tingkat instansi sesungguhnya (audit trail, rotasi kunci, kebijakan kata sandi formal) tetap belum diputuskan dan di luar cakupan versi ini" ([brief/PRD.md:261](brief/PRD.md#L261)). Retensi data resmi termasuk dalam kategori yang sama.

Saran jawaban untuk sidang bila ditanya: "Belum ada ketentuan resmi yang diberikan ke tim untuk versi prototipe ini. Aturan 12 bulan yang diterapkan adalah nilai default yang wajar berdasarkan analisis teknis (bukan ketentuan instansi), dan dirancang agar mudah diubah — cukup satu angka konfigurasi — begitu ketentuan resmi tersedia." Ini konsisten dengan status "belum diputuskan" yang memang sudah didokumentasikan di PRD, jadi tidak menciptakan klaim baru yang perlu dipertanggungjawabkan.

Tindak lanjut yang disarankan (bukan untuk dijawab sekarang): tanyakan ke pembimbing OJT/Pussiber apakah ada aturan retensi data OSINT yang berlaku, sebelum sistem ini naik status dari prototipe ke operasional.

### 2.5 Status: sudah diimplementasikan (29 September 2026)

Catatan implementasi: perintah dry-run/terapkan mengikuti konvensi yang sudah ada di proyek ini (`sinkron-negara`, `perbaiki-pelaku`) — flag-nya `--terapkan` (bukan `--uji` seperti draf awal), default TANPA flag berarti uji coba, tidak menulis apa pun.

File yang diubah/ditambah:
- `backend/app/models.py` — `Berita.teks_mentah` jadi nullable, kolom baru `teks_diarsipkan_pada`.
- `backend/crawler/retensi.py` (baru) — logika arsip bertingkat lengkap: kosongkan teks berita relevan >365 hari / tidak relevan atau gagal >90 hari (kecuali pernah dikoreksi manusia — `Klasifikasi.dikoreksi_oleh`, yang juga otomatis melindungi seluruh berita `admin_input` karena kolom itu terisi sejak baris dibuat, lihat docstring modul), hapus kandidat GDELT basi (ditolak/duplikat >90 hari, baru tak terpromosikan >180 hari), hapus `log_crawl` >2 tahun.
- `backend/jalankan_crawler.py` — subperintah baru `retensi [--terapkan]`.
- `backend/crawler/scheduler.py` — job mingguan `retensi`, Minggu 03:00 WIB (jam paling sepi di antara job lain).
- `backend/app/routers/admin.py` — `POST /api/admin/berita/{id}/proses-ulang` menolak (409) berita yang teksnya sudah diarsipkan.
- `backend/app/schemas.py` / `backend/app/routers/berita.py` — `teks_diarsipkan_pada` ikut dikirim di `BeritaRingkasOut`; `MetaDataOut.total_teks_diarsipkan` (angka total untuk halaman Tentang Data, sejalan dengan prinsip kejujuran data).
- `backend/app/migrasi_retensi.py` (baru) — migrasi manual untuk database yang sudah ada; jalankan `python -m app.migrasi_retensi`.
- `frontend/src/lib/types.ts`, `frontend/src/lib/berita-map.ts`, `frontend/src/lib/api.ts` — field baru diteruskan ke tipe frontend.
- `frontend/src/components/NewsDetail.tsx` — keterangan "teks asli diarsipkan, buka sumber" saat `teks_diarsipkan_pada` terisi.
- `frontend/src/app/tentang-data/page.tsx` — bagian baru "Retensi data (teks artikel)" menjelaskan kebijakan secara terbuka + angka `total_teks_diarsipkan` nyata dari database; sekalian memperbaiki teks lama di bagian "Akses & batasan prototipe" yang masih menyebut dashboard publik tanpa akun (sudah tidak akurat sejak login wajib 9 September 2026).

Ekspor arsip `.jsonl.gz` (poin 2 di bagian 2.4) **belum dikerjakan** — masih rekomendasi, belum diimplementasikan. Kalau nanti dikerjakan, titik yang tepat adalah di dalam `_arsipkan_teks_berita()` (`backend/crawler/retensi.py`), sebelum `teks_mentah` di-set `None`.

**Perlu dijalankan sebelum deploy ke database yang sudah ada:** `python -m app.migrasi_retensi` (lihat `backend/README.md`). Sudah dijalankan dan diverifikasi di database pengembangan (0 baris terdampak — wajar, dataset proyek ini masih berumur beberapa bulan, jauh di bawah ambang 12 bulan/90 hari).

### 2.6 Verifikasi

Tes pytest baru di `backend/tests/test_retensi.py` (7 tes, total 96 tes backend lulus): berita relevan >365 hari teksnya kosong tapi baris/ringkasan/klasifikasi utuh; berita <365 hari tidak tersentuh; berita terkoreksi manusia tidak pernah diarsipkan walau sangat tua; berita tidak relevan diarsipkan lebih cepat (90 hari) daripada yang relevan; berita yang belum pernah diproses AI (`status_ai='menunggu'`) tidak disentuh sama sekali; kandidat GDELT dan `log_crawl` basi terhapus sesuai ambang masing-masing, yang belum basi maupun berstatus `dipromosikan` tidak tersentuh; mode tanpa `--terapkan` tidak menulis apa pun; `POST /api/admin/berita/{id}/proses-ulang` ditolak (409) untuk berita terarsip.

Dijalankan manual di database pengembangan: `python -m app.migrasi_sesi` dan `python -m app.migrasi_retensi` berhasil, `python jalankan_crawler.py retensi` (dry-run) berjalan bersih tanpa galat.

Belum diuji: perilaku setelah data benar-benar berumur >12 bulan (belum mungkin diuji manual sampai dataset proyek ini setua itu) — kebenarannya bergantung sepenuhnya pada tes pytest dengan tanggal buatan di atas. Juga belum diverifikasi manual: dashboard/peta/laporan mingguan tetap tampil normal untuk berita yang teksnya sudah diarsipkan (secara desain seharusnya tidak terpengaruh, karena ringkasan/klasifikasi/negara/entitas tidak ikut dikosongkan — tapi belum dicek langsung di browser).

---

## Ringkasan status

| Topik | Status | Langkah berikut |
|---|---|---|
| 1. Sesi login (A+B+C) | **Selesai diimplementasikan** (29 September 2026) | Jalankan `python -m app.migrasi_sesi` di database yang sudah ada, lalu uji manual di browser (bagian 1.5) |
| 2. Retensi — arsip bertingkat | **Selesai diimplementasikan** (29 September 2026), default 12 bulan | Jalankan `python -m app.migrasi_retensi` di database yang sudah ada; job mingguan sudah terjadwal otomatis |
| 2.4 poin 2 (ekspor arsip .jsonl.gz) | Belum dikerjakan — masih rekomendasi | Opsional, bisa ditambahkan di `_arsipkan_teks_berita()` (`backend/crawler/retensi.py`) kapan pun |
| 2.4 poin 3 (ketentuan instansi) | Di luar cakupan versi ini | Tanyakan ke pembimbing sebelum status naik ke operasional |
