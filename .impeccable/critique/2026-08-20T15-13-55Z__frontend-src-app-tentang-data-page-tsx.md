---
target: tentang-data page
total_score: 29
max_score: 40
na_heuristics: 
p0_count: 1
p1_count: 2
timestamp: 2026-08-20T15-13-55Z
slug: frontend-src-app-tentang-data-page-tsx
---
Method: dual-agent (A: a01521c3900ee1f9f · B: acf086fda4dea0925)

## Skor Kesehatan Desain
| # | Heuristik | Skor |
|---|---|---|
| 1 | Visibilitas Status Sistem | 3 |
| 2 | Kecocokan dengan Dunia Nyata | 4 |
| 3 | Kendali & Kebebasan Pengguna | 2 |
| 4 | Konsistensi & Standar | 3 |
| 5 | Pencegahan Kesalahan | 3 |
| 6 | Pengenalan, Bukan Mengingat | 2 |
| 7 | Fleksibilitas & Efisiensi | 2 |
| 8 | Estetika Minimalis | 3 |
| 9 | Membantu Pemulihan Kesalahan | 3 |
| 10 | Bantuan & Dokumentasi | 4 |
| Total | | 29/40 (Good) |

## Vonis Kekhususan Desain
Ditulis untuk produk ini (traktat nyata, platform nyata, tanggal audit nyata,
temuan Antara/Tempo/Republika memblokir bot AI). Detektor statis 0 temuan
(keterbatasan mode regex TSX); detektor peramban (live) menemukan 19x
low-contrast, ~53x teks <11px, 19x nested-cards, 8x baris terlalu panjang.

## Masalah Prioritas
[P0] Temuan terpenting (media Indonesia blokir bot AI) terkubur di paragraf
     terakhir, 11px, --ink-faint (~2:1 kontras). Fix: kotak sorotan dekat atas.
[P1] Teks pemikul bukti (catatan kepatuhan, paragraf penutup) pakai
     --ink-faint/--ink-soft, gagal WCAG AA di beberapa titik (turun ke 2,1:1).
[P1] Tabel di HP (390px) overflow tanpa isyarat visual — 4 dari 5 kolom
     tersembunyi tanpa fade/shadow.
[P2] Tidak ada progressive disclosure — seluruh halaman render penuh untuk
     audiens sekali-lihat tanpa narasi.
[P3] "Asal" berarti dua hal berbeda (asal input vs negara asal) di halaman
     yang sama.

## Persona Red Flags
Sam: kontras gagal WCAG AA, tabel HP overflow tanpa isyarat.
Alex: nol sortir/filter/anchor untuk audiens pemakaian berulang.
Jordan: bukti puncak halaman butuh 5 layar tanpa tanda tujuan.

## Minor Observations
"Model yang dipakai: belum ada ringkasan tersimpan" salah jawab pertanyaan;
<code> tidak konsisten (robots.txt vs ToS); disclaimer AI diulang 2x; kode
negara 10px di bawah ambang.

## Questions
1. Kenapa bukti terkuat ada di paragraf terkecil/paling akhir?
2. Apa yang berubah kalau penguji-sidang vs analis-rutin dipisah sebagai dua
   mode baca (ringkas-dulu vs bisa-diperluas)?
