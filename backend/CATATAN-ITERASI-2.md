# Catatan Iterasi 2 — Increment 1 (11 Agustus 2026)

Dokumen ini bagian dari siklus Agile: *Perencanaan → Analisis → Desain →
Implementasi → Pengujian → Review*. Isinya apa yang dibangun, apa yang diuji,
dan temuan yang mengubah rencana — termasuk yang mengubah brief.

## Sprint goal increment ini

Bangun jalur data deterministik (RSS → filter → dedup → PostgreSQL) **tanpa
menyentuh AI sama sekali**, supaya bisa diuji penuh meski kuota AI habis.

Alasan pemilihan: kuota Gemini free tier habis di hari yang sama. Alih-alih
menunggu, pekerjaan diurutkan ulang ke bagian yang tidak bergantung pada AI —
penerapan langsung prinsip backlog cair di brief bagian 11.

## Yang selesai & terverifikasi

| Komponen | Status | Bukti pengujian |
|---|---|---|
| PostgreSQL 16 via Docker | ✅ | `SELECT version()` menjawab |
| 9 tabel + CHECK constraint | ✅ | `\dt` + query `pg_constraint` |
| Verifikasi 10 kandidat RSS | ✅ | robots.txt + parse feed, hasil di bawah |
| `fetcher_rss.py` | ✅ | 35 entri terambil dari 2 feed |
| `filter_negara.py` | ✅ | 5 dari 35 lolos filter Prancis |
| `dedup.py` | ✅ | run kedua: 5 duplikat, 0 tersimpan |
| Penanganan kegagalan AI | ✅ | 429 → status tetap `menunggu`, bukan `gagal` |

Hasil ingest nyata: **35 entri diambil → 5 lolos filter → 5 tersimpan**, semua
`status_ai='menunggu'`, teks 2.490–15.731 karakter (artikel penuh, bukan
potongan RSS), UTF-8 benar (`Scorpène`).

Salah satu hasilnya: *"PT PAL Cuts First Steel for Indonesia's Scorpène Evolved
Submarine"* — kerja sama Indonesia–Prancis, tepat sasaran cakupan proyek.

## Temuan yang mengubah rencana

### 1. Janes tidak boleh di-crawl (mengubah brief bagian 2)

`janes.com/robots.txt` berisi `Disallow: /` untuk semua bot. Brief bagian 2
mencantumkan Janes sebagai sumber data. Sesuai brief bagian 4 sendiri (wajib
cek robots.txt), Janes **dikeluarkan** dari crawler otomatis. Kalau isinya
tetap diperlukan, jalurnya input manual admin.

**Aksi**: perbarui brief bagian 2 — hapus Janes dari daftar sumber crawler,
atau beri catatan "input manual saja".

### 2. Tiga kolom DB di luar brief bagian 7

Sudah didokumentasikan di docstring `app/models.py`, ringkasnya:

- `klasifikasi.matra` menerima 5 nilai (+`lintas-matra`) — dari temuan
  checkpoint Iterasi 1.
- `berita.status_ai` — antrean pemrosesan, wajib karena kuota memaksa batch
  terpotong lintas hari.
- `klasifikasi.relevan` + `alasan_klasifikasi` — audit trail berita yang
  ditolak filter AI, supaya "kenapa ini tidak muncul" bisa ditelusuri.

**Aksi**: perbarui skema di brief bagian 7.

### 3. Port 5432 bentrok dengan PostgreSQL lokal

Mesin dev sudah punya PostgreSQL sebagai Windows Service di 5432. Windows
membiarkan dua proses bind ke port yang sama tanpa error, dan koneksi diam-diam
nyasar ke server yang salah (gejalanya: `password authentication failed`
padahal container baru dibuat). Container dipindah ke **5433**.

### 4. Feed tanpa teks penuh ditunda, bukan diproses separuh

Dari 6 feed yang lolos etika, hanya 2 (Defense News, Naval News) yang memuat
teks artikel penuh. Empat lainnya (Breaking Defense, Opex360, Defence Blog)
hanya memuat ringkasan. Memprosesnya sekarang akan menghasilkan `teks_mentah`
berisi potongan — dan ringkasan AI dari potongan itu akan terlihat wajar tapi
sebenarnya miskin informasi, tanpa ketahuan. Sengaja dilewati sampai fetch
halaman artikel diimplementasikan.

Opex360 (Prancis, liputan Rafale tebal) jadi prioritas saat fitur itu dibuat.

## Kendala yang belum terpecahkan

### Kuota AI vs target 20-30 berita

Kuota 20 request/hari ÷ 3 request per artikel = **~6 artikel/hari**. Target
pilot 20-30 berita berarti **4-5 hari** pemrosesan berturut-turut. Fase ingest
sudah dipisah supaya ini tidak memblokir pengumpulan data, tapi angkanya perlu
masuk laporan pendanaan.

### RSS hanya memuat berita terbaru

Feed hanya menyimpan 10-25 entri terakhir. Dengan ~5 berita Prancis per sapuan,
mengumpulkan 20-30 berita butuh crawl harian selama beberapa hari — atau GDELT
API, yang mendukung query rentang tanggal ke belakang. **GDELT jadi prioritas
increment berikutnya**, bukan opsional.

### Presisi filter negara belum diukur

5 berita lolos filter, tapi belum diperiksa manual apakah semuanya benar-benar
tentang Prancis. Contoh yang perlu dicek: *"Thales Australia whips together
armed UGV"* — memicu kata "thales" tapi konteksnya Australia. Perlu review
manual untuk mengukur presisi sebelum daftar kata kunci diperluas.

## Rencana increment berikutnya

1. Review manual 5 berita hasil filter — ukur presisi, sesuaikan kata kunci.
2. Implementasi GDELT (`fetcher_gdelt.py`) untuk backfill rentang tanggal.
3. Jalankan `proses_ai` bertahap saat kuota pulih, sampai antrean habis.
4. Endpoint API (`app/routers/berita.py`) + `app/main.py`.
5. `scheduler.py` (APScheduler) — paling akhir, setelah alur manual stabil.
