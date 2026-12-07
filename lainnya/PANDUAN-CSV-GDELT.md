# Jalur GKG CSV GDELT — Catatan Pemasangan

Dipasang 21 Agustus 2026. Dokumen ini semula panduan rencana; sekarang
mencatat apa yang benar-benar terpasang, termasuk dua koreksi terhadap
rencana awal dan dua temuan yang masih terbuka.

## Cara pakai

```powershell
# Uji kecil (4 berkas satu hari, ~14 MB)
python jalankan_crawler.py gdelt --sumber csv --sejak 2026-08-20 --sampai 2026-08-20 --berkas-per-hari 4

# Pemakaian normal (12 berkas per hari, ~42 MB/hari)
python jalankan_crawler.py gdelt --sumber csv --sejak 2026-08-15 --sampai 2026-08-21

# Jalur lama tetap ada, tidak berubah perilakunya
python jalankan_crawler.py gdelt --sumber api --negara CHN IDN
```

Berkas zip tidak disimpan ke disk — diproses dari memori lalu dibuang,
karena berkasnya permanen tersedia di server GDELT.

Belum dimasukkan ke `scheduler.py` atas keputusan pengguna: dijalankan
manual dulu beberapa hari untuk diamati.

## Dua koreksi terhadap rencana awal

1. URL `masterfilelist` yang ditulis di rencana salah (404). Yang benar
   `http://data.gdeltproject.org/gdeltv2/masterfilelist.txt`.
2. GKG 2.0 terbit **tiap 15 menit**, bukan harian — 96 berkas/hari,
   ~3,5 MB masing-masing. Berkas harian yang ada di
   `data.gdeltproject.org/gkg/` itu GDELT 1.0, skema berbeda.

## Keputusan desain terpenting: tema GKG tidak dipakai menyeleksi

Diukur pada berkas nyata `20260821074500` (761 baris):

| Saringan | Lolos | Presisi kasar |
|---|---|---|
| Tema GKG (MILITARY/TAX_WEAPONS/ARMEDCONFLICT) + negara GKG | 98 | ~10% |
| `filter_negara.py` proyek ini (atas judul) | 60 | — |
| + `filter_topik.py` proyek ini | 7 | ~80% |

Tema GKG terlalu longgar: `TAX_MILITARY_TITLE` cocok pada penyebutan
pangkat apa pun, dan `V1Locations` menandai negara mana pun yang
disinggung — termasuk negara asal medianya sendiri. Hasilnya berita
Colgate India, Carlsberg, dan King Charles ikut lolos, plus kelas
positif-palsu wajib militer yang sudah ditangani `FRASA_BATAL`.

Maka GKG dipakai **hanya sebagai penemu URL dan judul**; seleksinya
diserahkan ke dua filter proyek yang sudah teruji sejak Siklus 4.
Konsekuensi yang disengaja: tidak ada kosakata baru yang perlu
dipelihara, dan perbaikan filter otomatis ikut memperbaiki jalur ini.

## Hasil uji coba nyata (20 Agustus 2026, 4 berkas)

```
  20260820000000: 1206 baris -> 6 lolos filter
  20260820060000:  802 baris -> 9 lolos filter
  20260820120000: 1431 baris -> 19 lolos filter
  20260820180000: 1584 baris -> 7 lolos filter
  disimpan: 40 kandidat
```

Bandingkan jalur DOC API pada hari yang sama: 1 kandidat, lalu diblokir
batas laju setelah 2 kueri.

Sebaran negara: RUS 21, USA 8, IND 4, **CHN 4**, KOR 2, TUR 1, FRA 1.
CHN sebelumnya **nol** cakupan (lihat `CATATAN-SIKLUS-6.md` Tugas 2),
jadi jalur ini memang menjawab kekosongan yang jadi alasan risetnya.

## Dua temuan yang MASIH TERBUKA (belum diperbaiki, menunggu keputusan)

**1. Duplikat sindikasi tidak digabung dalam satu batch.**
41 kandidat hanya berisi 29 judul unik. Satu berita Ukraina muncul 9x
dan satu lagi 4x, masing-masing di domain berbeda dengan URL berbeda.
`sapu()` memeriksa `hash_dedup` hanya terhadap tabel `berita`, tidak
terhadap sesama kandidat — perilaku lama yang baru kelihatan sekarang
karena volume jalur CSV jauh lebih besar. Pemborosan ~32%.

**2. RUS condong ke liputan perang, bukan teknologi pertahanan.**
Dari 21 kandidat RUS, sebagian besar berita serangan rudal ke Kyiv.
Lolos `filter_topik.py` karena memang menyebut rudal/drone, tapi
cakupan brief adalah teknologi dan kerja sama pertahanan, bukan
pelaporan konflik. Perlu diputuskan apakah ini diterima apa adanya
(nanti disaring lapis AI `relevan`) atau butuh frasa pembatal baru.

Keduanya **tidak** diperbaiki dalam pemasangan ini — di luar lingkup
prosedur pemasangan yang disepakati.
