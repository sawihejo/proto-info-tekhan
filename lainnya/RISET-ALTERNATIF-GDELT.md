# Riset Alternatif GDELT (Siklus 6, Tugas 4)

Tanggal: 21 Agustus 2026. Riset saja, tidak ada jalur baru yang dibangun,
sesuai keputusan pengguna.

## 4a. Diagnosis blokir

Satu permintaan tes ke `api.gdeltproject.org/api/v2/doc/doc` (bukan
diulang) mengembalikan **HTTP 200** dengan artikel nyata — blokir 429
sejak 20 Agustus **sudah lepas sendiri**, bukan blokir permanen.

Namun sapuan nyata (`jalankan_crawler.py gdelt`, 26 kueri, jeda 6 detik)
kena batas laju lagi setelah hanya **2 kueri**, dengan pesan resmi:

```
Please limit requests to one every 5 seconds or contact
kalev.leetaru5@gmail.com for larger queries. All high-traffic users
should switch to our ngrams dataset.
```

Kesimpulan diagnosis: DOC API GDELT bisa dipakai untuk kueri sangat
sedikit dan jarang (hasilnya 1 kandidat CHN tersimpan), tapi **tidak
andal untuk sapuan rutin 10 negara x 5 matra** seperti yang dibutuhkan
proyek ini. Blog resmi GDELT ("Behind The Scenes: API Quotas") menyebut
kuotanya memang sengaja dibatasi ketat untuk semua pengguna hosted API,
tanpa angka pasti — dan rekomendasi resmi mereka sendiri untuk kueri
volume tinggi adalah pindah ke dataset lain, bukan API ini
([sumber](https://blog.gdeltproject.org/behind-the-scenes-api-quotas-the-impact-of-a-fraction-of-a-qps/)).

## 4b. Jalur yang diselidiki

| Jalur | Cara akses | Batas laju | Perlu akun/kunci | Cakupan tanggal | Isi | Ongkos |
|---|---|---|---|---|---|---|
| **DOC API 2.0** (dipakai sekarang) | HTTP GET per kueri kata kunci | ~1 permintaan/5 detik, blokir IP kalau dilanggar, durasi blokir tidak pasti | Tidak | Sejak 2017 | Metadata + URL artikel (judul, domain, bahasa, negara sumber) — teks penuh masih harus diambil sendiri lewat `fetcher_artikel.py` | Gratis |
| **Event Database (CSV harian)** | Unduh langsung `data.gdeltproject.org/events/index.html`, berkas `.export.CSV.zip` per hari | Tidak ada — file statis, tanpa API | Tidak | 1979-sekarang (detail penuh sejak 2015) | Kode peristiwa CAMEO (aktor, aksi, lokasi) + kolom `SOURCEURL` menunjuk artikel asli. **Bukan pencarian kata kunci** — perlu memetakan negara/topik lewat kode CAMEO dan `Actor*CountryCode`, bukan `cocok_negara()` yang sudah ada | Gratis |
| **Global Knowledge Graph (GKG)** | Sama seperti Event DB, berkas terpisah, kolom `V2Themes`/`V2Organizations` lebih dekat ke topik bebas teks | Tidak ada — file statis | Tidak | Sejak April 2013 | `DocumentIdentifier` (URL artikel), tema/organisasi terdeteksi otomatis — bisa dicocokkan ke tema militer/pertahanan tanpa keluar dari kata kunci sendiri, tapi ontologi tema GDELT beda dari kosakata `filter_negara.py`/`filter_topik.py` | Gratis |
| **Web NGrams 3.0** (rekomendasi resmi GDELT untuk pengguna kena batas laju) | Unduh JSON unigram per menit, 152 bahasa, mencakup semua yang GDELT pantau | Tidak ada — file diunduh, bukan API | Tidak | Diperbarui tiap menit | Hanya kata/frasa + hitungan kemunculan, **tidak ada judul/URL artikel utuh** — tidak cocok untuk kebutuhan proyek ini (butuh URL untuk diambil teksnya) | Gratis |
| **GDELT di Google BigQuery** | Kueri SQL atas dataset publik `gdelt-bq` (Event + GKG) lewat akun Google Cloud | Dibatasi kuota BigQuery, bukan kuota GDELT | Ya, akun Google Cloud (bisa tanpa kartu tagihan untuk tier gratis) | Sama seperti CSV (1979/2015-sekarang, per 15 menit) | Sama seperti CSV/GKG di atas, tapi bisa `WHERE` bebas (mis. `V2Themes LIKE '%MILITARY%'` + filter negara) tanpa rate-limit sama sekali | **1 TB pemrosesan gratis/bulan** (dokumentasi Google), cukup besar untuk kueri terarah tapi bisa habis kalau `SELECT *` tanpa filter |
| **Kontak kuota lebih besar** | Email `kalev.leetaru5@gmail.com` (tercantum langsung di pesan 429 yang kami terima) | — | Perlu korespondensi manual, tidak instan | — | — | Tidak diketahui, tidak dicoba (di luar cakupan riset ini) |
| **Agregator pembanding** (mis. NewsAPI.org/APITube) | REST API komersial | Tergantung tingkatan | Ya, API key | Bervariasi (umumnya 1-3 bulan pada tingkat gratis) | Judul, ringkasan, kadang isi penuh | **Berbayar** untuk kuota realistis (tingkat gratis biasanya <1000 permintaan/hari dan riwayat pendek) — kontradiksi dengan prinsip proyek "tanpa biaya berlangganan pihak ketiga" |

## 4c. Rekomendasi berperingkat

1. **GDELT di BigQuery (peringkat 1).** Data sama persis dengan yang
   sudah dipakai (Event + GKG), tapi diakses lewat SQL tanpa rate-limit
   DOC API sama sekali — kueri `V2Themes`/`V2Organizations` LIKE kata
   kunci pertahanan, digabung filter negara lewat `V2Locations`,
   menghasilkan `DocumentIdentifier` (URL) yang lalu masuk ke
   `fetcher_artikel.py` yang SUDAH ADA tanpa perubahan (invarian "satu
   baris `berita` = teks penuh ada" tetap terjaga karena kandidat tetap
   masuk `kandidat_berita` dulu, sama seperti alur GDELT sekarang).
   **Risiko:** perlu akun Google Cloud (walau gratis), dan skema
   `V2Themes` GDELT tidak identik dengan kosakata `filter_negara.py` —
   pemetaan ulang kata kunci ke tema GDELT perlu percobaan, bukan
   langsung pakai.

2. **Event/GKG CSV harian (peringkat 2, cadangan tanpa akun apa pun).**
   Kalau BigQuery/akun Google tidak diinginkan, berkas CSV harian bisa
   diunduh langsung tanpa autentikasi sama sekali. **Risiko:** volumenya
   besar (satu berkas per hari, seluruh dunia), butuh penyaringan lokal
   sendiri (bukan kueri sisi-server seperti BigQuery), jadi lebih berat
   diproses tapi sepenuhnya bebas rate-limit.

3. **Tetap pakai DOC API, tapi hanya untuk sapuan sangat kecil dan
   jarang (peringkat 3, status quo).** Terbukti masih bisa dipakai
   (1 kandidat CHN berhasil hari ini), asal jumlah kueri per sesi
   dijaga sangat kecil (satu-dua kueri, bukan puluhan) dan tidak
   dipaksakan tiap hari. Tidak butuh perubahan kode sama sekali.

4. **Menghubungi kontak kuota GDELT (peringkat 4, tidak mendesak).**
   Alamat kontak sudah ada di pesan error, tapi hasilnya tidak pasti dan
   butuh korespondensi manual. Bisa dicoba kapan saja tanpa
   mengorbankan opsi lain, tapi jangan dijadikan sandaran utama.

5. **Web NGrams 3.0 — TIDAK direkomendasikan** untuk kebutuhan proyek
   ini: tidak menyediakan URL artikel, hanya hitungan kata, sehingga
   tidak bisa diisi ke tabel `kandidat_berita`/`berita` yang mewajibkan
   URL dan teks penuh.

6. **Agregator berita komersial — TIDAK direkomendasikan** untuk
   dibangun sekarang: kuota gratisnya terlalu kecil untuk kebutuhan
   sapuan rutin, dan versi berbayar berarti biaya berlangganan yang
   belum jadi bagian brief.

## Yang harus tetap dihormati apa pun jalur yang dipilih nanti

- `DOMAIN_DILARANG` di `crawler/fetcher_gdelt.py` (Janes, karena
  `robots.txt`-nya melarang seluruh perayap) — berlaku untuk sumber apa
  pun, termasuk kalau kandidat datang dari BigQuery/CSV.
- Invarian proyek: satu baris di `berita` berarti teks penuhnya ada.
  Metadata tanpa teks tetap masuk `kandidat_berita`, bukan `berita`
  langsung — berlaku sama untuk jalur BigQuery/CSV karena keduanya juga
  hanya memberi metadata + URL, bukan teks penuh.

## Keputusan yang masih menunggu pengguna

Riset ini berhenti di rekomendasi. **Belum ada kode jalur baru yang
dibangun** — memilih BigQuery/CSV berarti menulis modul
`fetcher_bigquery.py` atau `fetcher_gdelt_csv.py` baru (pekerjaan
siklus berikutnya, menunggu keputusan jalur mana yang dipilih).
