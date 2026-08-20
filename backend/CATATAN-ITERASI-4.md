# Catatan Iterasi 4 — Perluasan Data

Tanggal: 20 Agustus 2026
Sprint goal (brief bagian 12): *"perluas bertahap ke negara mitra lain"*
Deliverable: dataset representatif multi-negara

---

## Temuan yang mengubah rencana

Rencana awal hari ini adalah GDELT + kata kunci 6 negara + penjadwal, dengan
pengambil halaman artikel sengaja dilewati. Tiga pengukuran membalik urutan itu:

**1. GDELT tidak mengembalikan teks artikel.** Hanya judul, URL, tanggal,
domain, bahasa, dan negara penerbit. Pipeline AI butuh teks penuh.

**2. Feed RSS berteks penuh ternyata langka.** Sepuluh kandidat feed diuji
langsung; **nol** yang memuat teks penuh:

| Feed | Entri | Median panjang teks |
|---|---|---|
| The Diplomat | 96 | 132 |
| TASS | 100 | 125 |
| IDRW | 30 | 291 |
| Army Recognition, Janes, Defence Connect, Defense-Aerospace, Militarnyi, Shephard, Overt Defense | — | gagal ambil (404/403/406) |

Defense News dan Naval News, dua feed yang selama ini dipakai, ternyata
**pengecualian**, bukan aturan.

**3. Karena itu pengambil halaman artikel bukan pelengkap, melainkan penghambat
tunggal.** Tanpanya: GDELT buntu, feed baru buntu, dan tiga sumber yang sudah
terdaftar tetap tidur. Tidak ada jalur mana pun menuju penambahan data.

Urutan pengerjaan diubah: pengambil halaman artikel dikerjakan **pertama**.

## Keputusan etika

`robots.txt` sepuluh domain diperiksa dan hasilnya terbelah bersih:

| Kelompok | Domain | Aturan `*` | Bot AI diblokir |
|---|---|---|---|
| A | Opex360, Naval News, Defence Blog, Breaking Defense, Defense News | hanya `/wp-admin/` dsb. | tidak ada |
| B | The Diplomat, IDRW | hanya `/wp-admin/` | gptbot, **claudebot**, ccbot, google-extended, bytespider, amazonbot, applebot-extended, meta-externalagent |

**Hanya Kelompok A yang diambil.** Kelompok B secara teknis mengizinkan
`User-agent: *` — dan crawler ini memang bukan ClaudeBot. Tetapi sembilan nama
yang mereka blokir punya satu kesamaan: mengambil teks untuk diberikan ke model
bahasa, yang persis dilakukan pipeline ini. Mengambilnya berarti melakukan hal
yang aturan itu dibuat untuk mencegah, di bawah nama yang belum sempat mereka
daftarkan.

Sejalan dengan preseden Janes pada Iterasi 2 (dikeluarkan walau isinya
dibutuhkan). Jalur untuk ketiganya: input manual admin.

---

## Yang dikerjakan & buktinya

### 1. `crawler/fetcher_artikel.py` — pengambil halaman artikel

Penjaga berlapis, sengaja gagal ke arah menolak: daftar putih domain →
`robots.txt` diperiksa saat jalan → `crawl-delay` situs dihormati → ambang
panjang minimum 800 karakter (di bawah itu dianggap gagal ekstrak, artikelnya
dilewati, bukan disimpan setengah).

Uji terhadap tiga sumber yang selama ini tidur — **6 dari 6 berhasil**:

| Sumber | Panjang di feed | Setelah ambil halaman |
|---|---|---|
| Breaking Defense | 147, 120 | 2.354, 2.964 |
| Opex360 | 524, 546 | 3.109, 2.942 |
| Defence Blog | 357, 394 | 2.551, 2.747 |

Penjaga daftar putih diuji: The Diplomat, IDRW, Janes, dan domain acak
semuanya ditolak dengan alasan yang benar.

### 2. Kata kunci 6 negara + tingkat `kecuali`

RUS, IND, QAT, ITA, CHN, AUS diisi. Satu mekanisme baru diperlukan: **frasa
geografis yang memuat nama negara tanpa membicarakan negaranya**. "South China
Sea" muncul di hampir tiap artikel Indo-Pasifik; tanpa penjaga, CHN menyala di
mana-mana. Ini "Thales Australia" versi geografis, dan tingkat ENTITAS tidak
menolong karena "china" ada di tingkat NEGARA yang boleh berdiri sendiri.

Redaksi frasa dilakukan **per negara**, bukan global — artikel tentang Laut
Cina Selatan bisa tetap membahas Tiongkok di kalimat lain.

Keputusan yang perlu dibaca sebagai keputusan:
- **`fremm` ke `ITA.entitas`, bukan `ITA.platform`.** FREMM program bersama
  Prancis-Italia dan sudah ada di `FRA.platform`. Sebagai platform di kedua
  negara, tiap artikel FREMM memicu tarik-menarik pelaku. Sebagai entitas,
  Italia baru dihitung bila artikelnya menyebut Italia — perilaku FRA yang
  sudah diverifikasi Iterasi 2 tidak berubah sama sekali.
- Ditolak masuk daftar: `"hal"` (tabrakan dengan kata Indonesia), `"ppa"`
  telanjang, `"jf-17"`, `"thales australia"`.

**Verifikasi (`jalankan_crawler.py uji-filter`):**
- Regresi terhadap 34 berita tersimpan: **0** negara lama hilang atau berubah
  pemicunya. Baselinenya `berita.catatan_filter`, yang membekukan pemicu apa
  adanya saat ingest — jadi tidak ada salinan `PROFIL` lama yang harus dirawat.
- 7 kasus jebakan: **semua lulus** (Thales Australia, South China Sea, Indian
  Ocean, Qatar Airways, FREMM tanpa Italia, dan regresi pembobotan Scorpène).

### 3. Ambang bukti yang TIDAK dipasang — dan alasannya

Kata kunci baru memunculkan 16 relasi, sebagian jelas sebutan latar ("US Army
requests 133,000 GMLRS rockets" memicu Rusia lewat konteks perang Ukraina).
Godaan wajarnya: tuntut bukti lebih kuat. Tiga aturan kandidat diukur terhadap
54 relasi nyata:

| Aturan | Relasi lama bertahan | Relasi baru bertahan |
|---|---|---|
| ada kecocokan platform/entitas | 15 dari 38 | 2 dari 16 |
| kata kunci muncul di judul | 12 dari 38 | 3 dari 16 |
| minimal 2 pemicu | 24 dari 38 | 10 dari 16 |

Ketiganya membuang 14–26 relasi yang sudah benar demi menyingkirkan 6 yang
lemah. **Tidak dipasang.** Pemilahan subjek diserahkan ke `tentukan_peran()`
yang memang sudah menimbang bukti — pada berita-berita itu USA tetap terpilih
pelaku dan Rusia tercatat 'terlibat', yang memang benar apa adanya.

### 4. `crawler/fetcher_gdelt.py` + `sapu_gdelt.py` + tabel `kandidat_berita`

Fakta API yang diverifikasi langsung: batas laju **1 permintaan per 5 detik**,
429 dibalas **teks biasa bukan JSON**, dan **bisa menjangkau 2025** (kueri
`"Rafale" Indonesia` untuk 2025 → 75 artikel bertanggal Oktober–Desember 2025).

Hasil GDELT masuk tabel **terpisah**, bukan baris `berita` ber-status
'dilewati'. Alasannya invarian yang dipegang sejak `sumber_pilot.py`: satu
baris `berita` berarti teks penuhnya ada. Menaruh metadata GDELT di sana akan
(a) menggelembungkan `total_berita` di halaman transparansi, dan (b) membuat
tombol proses-ulang admin menjalankan AI atas teks kosong lalu menyimpan
ringkasan karangan sebagai data sah.

**Jalur penyimpanan diverifikasi tanpa jaringan** (6 dari 6 sesuai):
kanonikalisasi URL, dedup dua arah terhadap `berita` (URL *dan* hash — karena
`seendate` GDELT adalah kapan artikel terlihat, bukan terbit), konfirmasi
negara dari judul, dan penolakan domain terlarang.

**Sapuan sungguhan BELUM berhasil dijalankan penuh.** GDELT menempatkan IP ini
dalam cooldown panjang akibat pengujian berulang; jeda 45 detik masih
meloloskan satu permintaan, 60 dan 180 detik tidak. Kodenya berdegradasi
dengan benar — menunggu, mencoba sekali, lalu berhenti rapi sambil melaporkan
berapa kueri yang belum dijalankan.

### 5. `crawler/scheduler.py` + tabel `log_crawl`

TODO lama merujuk fungsi `jalankan_pipeline_harian` yang **tidak pernah ada**;
yang benar dua fase terpisah, dan pemisahan itu dipertahankan di jadwal.

**Cron tidak menegakkan apa pun.** Proses yang dijalankan ulang lima kali
sehari akan meng-crawl lima kali. Yang menegakkan brief bagian 4 adalah
`boleh_jalan()` yang membaca `log_crawl`. Diuji tiga kondisi, **semua benar**:

| Kondisi | Hasil |
|---|---|
| belum pernah dijalankan | boleh |
| baru saja dijalankan | ditolak — "sudah berjalan 0.0 jam lalu" |
| 21 jam berlalu | boleh |

### 6. Cacat rancangan yang ditemukan saat menjalankan

`proses_ai()` dulu menghentikan seluruh batch pada kegagalan **pertama apa pun
jenisnya**. Alasannya masuk akal untuk kuota Gemini yang habis. Sejak pindah ke
Ollama alasan itu tidak berlaku: kegagalan yang muncul adalah HTTP 500 sesekali
saat server menukar model — sporadis, bukan menetap. Satu gangguan sesaat
membatalkan 30 artikel sisanya.

Diperbaiki: batch lanjut, kecuali kegagalan sementara terjadi **beruntun** 3
kali. Efeknya langsung terlihat — batch berikutnya menyelesaikan 24 artikel
walau sempat 2 kali kena 500.

### 7. Penghematan inferensi

`lanjut_meski_tidak_relevan` masih `True` sejak Iterasi 1, sehingga berita yang
ditolak filter relevansi **tetap diringkas penuh** — hasil yang tidak pernah
ditampilkan. Sekitar 29% dari batch pertama.

Diperbaiki lewat exception `BeritaTidakRelevan` yang membawa hasil
klasifikasinya, ditangkap eksplisit oleh crawler, status `dilewati` (nilai yang
sudah sah di `STATUS_AI_VALID` tapi belum pernah dipakai). Klasifikasinya tetap
disimpan supaya keputusan filter bisa diaudit.

**Bukan** dengan mengubah default fungsinya: `evaluasi.py` masih butuh perilaku
lama untuk menilai apakah filternya yang keliru.

---

## Hasil terhadap dataset

| | Sebelum | Sesudah |
|---|---|---|
| Berita | 34 | 68 |
| Sumber aktif | 2 dari 5 | 5 dari 5 |
| Negara berkata kunci | 5 dari 11 | 11 dari 11 |
| Negara sebagai pelaku | 4 | 7 |
| Bahasa | Inggris saja | Inggris + Prancis (9 artikel) |

Ingest tunggal: 70 entri diambil, 62 lolos filter (baseline Iterasi 2: 5 dari
35), 28 duplikat, **34 disimpan**, 2 dibuang karena teksnya tetap kurang.

---

## Belum selesai

1. **Sapuan GDELT sungguhan** — terhalang cooldown, bukan cacat kode. Coba lagi
   setelah beberapa jam, mulai dari satu negara dengan `--batas` kecil.
2. **Review manual 10 sampel per negara baru** — kata kunci baru lolos regresi
   dan kasus jebakan, tapi presisinya terhadap data nyata belum diukur seperti
   review 5 sampel pada Iterasi 2.
3. **Evaluasi formal** (brief bagian 10) — skor rubrik untuk konfigurasi Ollama
   masih kosong, alat confusion matrix belum ada. Data pasangannya sudah
   terkumpul lewat `klasifikasi.matra_ai`.
4. **Promosi kandidat GDELT** lewat antarmuka admin belum ada tombolnya.
5. **Rentang Januari 2025** belum tercapai — data masih 5–19 Agustus 2026.
   Ini yang menunggu sapuan GDELT berhasil.

## Kendala lingkungan yang berulang

Ollama kehilangan variabel `OLLAMA_MODELS` setiap kali servernya restart,
sehingga model di `E:\ollama-models` tidak terlihat dan pipeline gagal dengan
"model belum diunduh". Terjadi tiga kali dalam satu hari. Penanganannya
sementara: matikan proses `ollama`, jalankan ulang `ollama serve` dari shell
yang variabelnya sudah disetel.

Perbaikan permanen yang belum dilakukan: buat junction dari folder model
bawaan Ollama ke `E:\ollama-models`, supaya tidak lagi bergantung pada
variabel lingkungan.
