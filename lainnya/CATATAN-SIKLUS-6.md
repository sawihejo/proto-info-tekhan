# Catatan Siklus 6 — Penyempurnaan Cakupan & Fondasi Pengujian Otomatis

Tanggal: 21 Agustus 2026

Cakupan siklus ini dikonfirmasi bersama pengguna: fondasi test suite
pytest, validasi ulang daftar 10 negara, review manual kata kunci 6 negara
baru, dan riset alternatif GDELT. Tombol promosi kandidat GDELT (rencana
brief bagian 12) diganti item riset GDELT atas permintaan pengguna. Evaluasi
formal (rubrik + confusion matrix) sengaja **tidak** masuk cakupan siklus
ini.

---

## Tugas 1 — Fondasi test suite pytest

Repo ini sengaja menunda pytest saat Siklus 4 (tercatat di
`crawler/uji_filter.py`: "menambah kerangka pengujian di tengah Siklus 4
berarti dua hal baru yang harus dipahami sekaligus"). Sekarang waktunya.

**Ditambahkan:**
- `backend/requirements-dev.txt` (pytest, terpisah dari `requirements.txt` —
  produksi tidak pernah menjalankan pytest)
- `backend/pytest.ini`, `backend/tests/conftest.py`
- 6 berkas uji: `test_filter_negara.py`, `test_filter_topik.py`,
  `test_fetcher_rss.py`, `test_fetcher_artikel.py`, `test_dedup.py`,
  `test_schema_ai.py`

**37 tes, semua lulus**, tanpa Docker/jaringan/Ollama. Cakupannya sengaja
dibatasi ke fungsi murni (logika, tanpa database) sesuai keputusan pengguna;
uji endpoint API dan fixture database ditunda ke siklus berikutnya.

**Dua regresi wajib** mengunci dua bug nyata Siklus 5:
1. `_bahasa_aman("The korea Herald") is None` — feed Korea Herald mengisi
   tag `<language>` dengan nama medianya sendiri, yang dulu membatalkan
   seluruh transaksi ingest karena melebihi `VARCHAR(10)`.
2. `HasilKlasifikasi(confidence_score=90).confidence_score == 0.9` — model
   klasifikasi sesekali mengembalikan skala 0-100, yang dulu menghentikan
   batch AI di tengah jalan karena melanggar CHECK constraint database.

`crawler/uji_filter.py` **tidak dihapus**. Lapis 2 dan 3-nya
(`kasus_jebakan`, `kasus_topik`) memang disalin ke pytest, tapi tetap
dipanggil apa adanya oleh `jalankan()`. Lapis 1
(`bandingkan_terhadap_catatan`) sengaja tidak dipindah — nilainya justru
pada pengujian terhadap data nyata di database, sesuatu yang pytest murni
tidak bisa lakukan.

## Tugas 2 — Validasi ulang daftar 10 negara

Brief bagian 3 menulis daftar negara "perlu divalidasi ulang saat crawler
mulai berjalan". Crawler sudah berjalan (148 berita, 109 selesai, 39
dilewati, 0 menunggu/gagal), jadi validasinya sekarang punya data nyata.

Ditambahkan perintah `python jalankan_crawler.py cakupan` di
`jalankan_crawler.py` — dijadikan perintah tetap, bukan skrip sekali pakai,
karena query-nya melibatkan tiga tabel dengan join yang mudah salah
(`BeritaNegara.role`, bukan `peran`; `Klasifikasi.matra`, bukan
`Berita.matra`) dan angkanya akan ditanya berulang kali sepanjang laporan OJT.

**Hasil `cakupan` (peran = pelaku, relevan = True):**

| Negara | Matra ada | Belum ada |
|---|---|---|
| USA | darat, laut, udara, siber, lintas-matra | — (lengkap) |
| TUR | darat, laut, udara, lintas-matra | siber |
| AUS | laut, udara, lintas-matra | darat, siber |
| FRA | laut, udara, lintas-matra | darat, siber |
| IND | laut, udara, lintas-matra | darat, siber |
| KOR | darat, laut, lintas-matra | udara, siber |
| RUS | udara, lintas-matra | darat, laut, siber |
| QAT | udara | darat, laut, siber, lintas-matra |
| **CHN** | — | **seluruhnya** |
| **IDN** | — | **seluruhnya** |
| **ITA** | — | **seluruhnya** |

**Keputusan pengguna (21 Agustus 2026): daftar 10 negara DIPERTAHANKAN.**
Kekosongan CHN, IDN, ITA dicatat sebagai temuan validasi, bukan alasan
mengganti cakupan brief. Sebabnya sudah diketahui dan tercatat di
`CATATAN-SIKLUS-5.md`: GDELT terhalang batas laju pihak ketiga sejak 20
Agustus 2026 (lihat Tugas 4), dan 11 sumber RSS terdaftar tidak kebetulan
memuat ketiga negara ini sebagai pelaku pada periode crawl saat ini. Bukan
cacat filter maupun pipeline — `filter_negara.py` sudah punya kata kunci
untuk ketiganya sejak Siklus 4, tinggal menunggu sumber yang memuat
beritanya.

Matra **siber** tetap paling bolong (hanya USA, 4 berita). Sesuai arahan
pengguna sebelumnya, tidak dipaksakan — dicatat sebagai keterbatasan
cakupan sumber, bukan kesalahan filter.

## Tugas 3 — Review manual kata kunci 6 negara baru

Ditambahkan `crawler/review_kata_kunci.py` dan subcommand
`review-kata-kunci --tulis/--hitung`. Lembar `data/review/kata_kunci_2026-08-21.csv`
sudah dibuat (52 sampel: RUS 10, IND 10, QAT 6, ITA 6, CHN 10, AUS 10 —
QAT dan ITA di bawah target 10 karena relasinya memang belum sebanyak
itu, dicatat apa adanya, tidak dipaksakan). Menunggu kolom `benar`/`catatan`
diisi manusia sebelum `--hitung` dijalankan untuk data nyata.

## Tugas 4 — Riset alternatif GDELT

Lihat `RISET-ALTERNATIF-GDELT.md`. Ringkasan: satu permintaan diagnosis
menunjukkan blokir 20 Agustus sudah lepas sendiri (HTTP 200), tapi
sapuan nyata (`gdelt` CLI, 26 kueri) kena batas laju lagi setelah hanya
2 kueri — hanya 1 kandidat CHN ("Norinco" Indonesia) berhasil tersimpan.
Rekomendasi peringkat 1: GDELT di Google BigQuery (data sama, tanpa
rate-limit DOC API). Peringkat 2: unduh CSV Event/GKG harian langsung
(tanpa akun sama sekali). DOC API tetap bisa dipakai sesekali dalam
jumlah sangat kecil, bukan untuk sapuan rutin. Belum ada jalur baru yang
dibangun — menunggu keputusan pengguna.
