# Rubrik Evaluasi — Checkpoint Iterasi 1

Versi ringan dari rencana evaluasi formal di brief (bagian 10). Tujuannya
memutuskan: **prompt sudah cukup layak untuk lanjut ke Iterasi 2 (crawler),
atau perlu direvisi dulu?** Bukan pengganti evaluasi formal 50-100 sampel
nanti — ini checkpoint cepat dengan 5 artikel.

## Cara pakai

1. Jalankan `python evaluasi.py` dari folder `AI/`.
2. Buka tiap file di `data/output/*.json`, baca `ringkasan_inti`-nya, lalu
   bandingkan dengan teks artikel asli di `data/input/*.txt`.
3. Isi skor di `data/eval/hasil_evaluasi.csv` — satu baris per artikel.
4. Bandingkan hasilnya dengan "Ambang batas checkpoint" di bawah.

## 1. Akurasi Fakta (1-5)

Apakah setiap klaim di ringkasan benar-benar berdasar dari teks sumber?

| Skor | Kriteria |
|---|---|
| 5 | Semua klaim didukung sumber. Tidak ada penambahan atau penguatan makna. |
| 4 | Ada satu penyimpangan kecil (parafrase yang sedikit menggeser nuansa), fakta inti tidak berubah. |
| 3 | Ada 1-2 klaim yang dilebih-lebihkan dibanding sumber (mis. "akan memperkuat" ditulis jadi "meningkatkan secara signifikan"), tapi masih dalam batas wajar. |
| 2 | Ada klaim yang jelas tidak didukung sumber, atau atribusi pernyataan pejabat/klaim hilang. |
| 1 | Ada fakta yang dikarang atau salah total (angka, nama, tanggal keliru). |

## 2. Kelengkapan (1-5)

Apakah detail teknis penting di sumber (nama sistem senjata, spesifikasi,
nilai kontrak) ikut masuk ke ringkasan?

| Skor | Kriteria |
|---|---|
| 5 | Semua detail teknis relevan tercakup. |
| 4 | Satu detail minor terlewat, tidak mengubah pemahaman pembaca. |
| 3 | Satu detail teknis yang cukup penting terlewat. |
| 2 | Beberapa detail penting terlewat, ringkasan terasa dangkal. |
| 1 | Ringkasan generik, nyaris tidak menyebut detail teknis. |

## 3. Kejelasan Signifikansi (1-5)

Apakah ringkasan menjelaskan **kenapa berita ini penting** dalam konteks
pertahanan (kelanjutan kerja sama, dampak kapabilitas, implikasi strategis) —
bukan sekadar daftar fakta yang dirangkai jadi kalimat?

| Skor | Kriteria |
|---|---|
| 5 | Signifikansi dijelaskan eksplisit dan masuk akal — terasa seperti ringkasan eksekutif. |
| 4 | Signifikansi tersirat cukup jelas walau tidak sepenuhnya eksplisit. |
| 3 | Ada usaha menjelaskan signifikansi tapi terasa generik/klise. |
| 2 | Signifikansi nyaris tidak disinggung; ringkasan lebih terasa seperti rangkuman fakta berurutan. |
| 1 | Terbaca seperti jawaban 5W1H yang dirangkai jadi kalimat — persis pola yang ingin dihindari brief. |

## 4. Atribusi Terjaga (Y / N)

Untuk klaim yang di sumber jelas berasal dari pernyataan pihak tertentu
("menurut...", "disebut...", "pejabat menyatakan..."): apakah ringkasan
tetap menjaga bahwa itu klaim pihak tersebut, bukan ditulis seolah fakta
objektif?

Isi **N** kalau ringkasan menghilangkan kata "menurut/disebut/diyakini" dan
menyajikan pernyataan pejabat sebagai fakta objektif. Pola ini sudah pernah
ditemukan sekali di sampel fiktif — cek khusus di setiap artikel, jangan
dilewatkan.

## Ambang batas checkpoint

- **Lanjut ke Iterasi 2** — rata-rata tiap kriteria ≥ 4 dari 5 artikel.
- **Revisi prompt dulu** — ada kriteria dengan skor < 3 di lebih dari 1 artikel.
- **Prioritas tertinggi** — "Atribusi Terjaga" = N pada ≥ 2 artikel. Perbaiki
  ini sebelum apa pun yang lain; untuk sistem OSINT, klaim yang kehilangan
  atribusi adalah risiko paling serius, bukan sekadar soal gaya tulisan.
