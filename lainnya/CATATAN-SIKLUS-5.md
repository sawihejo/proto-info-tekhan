# Catatan Siklus 5 — Perluasan Data (lanjutan)

Tanggal: 21 Agustus 2026

---

## Hasil

| | Sebelum | Sesudah |
|---|---|---|
| Total berita | 68 | **148** |
| Selesai diringkas AI | 62 | 109 |
| Dilewati (tidak relevan) | 6 | 39 |
| Menunggu / gagal | 0 | 0 |

Dicapai lewat menjalankan ulang `ingest` + `ai` atas 11 sumber yang sudah
terdaftar (bukan menambah sumber baru) — feed RSS berganti isi tiap hari,
dan volume yang tersedia ternyata jauh lebih besar dari perkiraan awal.

## Cakupan negara x matra (peran = pelaku)

| Negara | Matra ada | Matra belum ada |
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

**Keputusan (21 Agustus 2026):** dicukupkan di titik ini, dilaporkan apa
adanya. Tiga negara (Tiongkok, Indonesia, Italia) belum punya satu berita
pelaku pun — GDELT masih terhalang blokir laju pihak ketiga (429 berulang,
sudah >24 jam sejak percobaan sebelumnya), dan 11 sumber RSS yang terdaftar
tidak kebetulan memuat berita ketiga negara ini sebagai pelaku pada periode
crawl saat ini. Bukan cacat pipeline — jalur GDELT dan pencarian sumber baru
per negara sudah disiapkan (lihat Siklus 4), tinggal dijalankan kalau
GDELT pulih atau ada keputusan menambah sumber.

Matra **siber** nyaris kosong di semua negara kecuali USA (4 berita). Sesuai
arahan, tidak dipaksakan — dicatat sebagai keterbatasan data cakupan sumber
saat ini, bukan kesalahan filter.

---

## Dua bug ditemukan & diperbaiki saat menjalankan pipeline

### 1. Field `bahasa` menyebabkan seluruh transaksi ingest gagal

Feed Korea Herald mengisi tag `<language>` dengan `"The korea Herald"`
alih-alih kode ISO seperti `"en"`. Kolom `berita.bahasa` dibatasi
`VARCHAR(10)`, dan nilai itu melebihi batas — membatalkan **seluruh**
transaksi INSERT, bukan cuma satu baris. Database tidak rusak (rollback
bersih), tapi run pertama gagal total tanpa satu pun berita tersimpan.

**Perbaikan:** `crawler/fetcher_rss.py` — `_bahasa_aman()` memvalidasi nilai
mentah cocok pola kode ISO (2-3 huruf, opsional wilayah) sebelum dipakai;
kalau tidak, dianggap "tidak diketahui" (None), bukan error.

### 2. `confidence_score` skala 0-100 melanggar CHECK constraint

Model klasifikasi (qwen3:4b) sesekali mengembalikan `confidence_score` dalam
skala 0-100 (mis. 90) walau prompt dan deskripsi field eksplisit meminta
0.0-1.0. Kolom `klasifikasi.confidence_score` dibatasi CHECK 0.0-1.0, dan
pelanggarannya menghentikan seluruh batch AI di tengah jalan — pada batch
kedua run ini, 24 dari 40 artikel belum sempat diproses saat kegagalan
terjadi.

**Perbaikan:** `AI/summarizer/schema.py` — `field_validator` pada
`HasilKlasifikasi.confidence_score`: nilai >1.0 dianggap skala persen
(dibagi 100), lalu tetap dijepit ke [0, 1] sebagai jaring pengaman untuk
kasus yang bahkan bukan skala persen.

## Satu perbaikan filter topik

Ditemukan dari antrean nyata (bukan diuji dulu): "Seventeen's Vernon
releases farewell single ahead of military enlistment" lolos penjaga topik
karena kata `"military"` sendirian cocok pada `"military enlistment"` (wajib
militer idola K-pop — topik reguler media Korea Selatan, bukan pertahanan).
Filter relevansi AI di hilir sudah menangkapnya (`dilewati`), tapi itu
membuang ~40 detik inferensi untuk sesuatu yang jelas bukan sasaran.

**Perbaikan:** `crawler/filter_topik.py` — frasa `"military enlistment"`,
`"military service"`, `"enlists for military"`, `"mandatory military"`
ditambahkan ke `FRASA_BATAL`. Kasus regresi ditambahkan ke
`crawler/uji_filter.py`; seluruh 13 kasus jebakan topik + kasus negara lama
tetap lulus setelah perubahan.
