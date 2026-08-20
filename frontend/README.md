# Frontend — Dashboard Berita Teknologi Pertahanan

Next.js 16 (App Router) + React 19 + Tailwind 4. Menampilkan berita yang sudah
dikumpulkan crawler dan diringkas AI, lewat globe 3D interaktif, filter, dan
panel admin.

```powershell
npm install
npm run dev        # http://localhost:3000
```

Backend harus hidup di `http://localhost:8000` (atur lewat `NEXT_PUBLIC_API_URL`
kalau berbeda). Kalau backend mati, dashboard tetap tampil dengan pemberitahuan
bahwa datanya tidak termuat — bukan layar kosong tanpa penjelasan.

## Baca ini sebelum menulis kode

`AGENTS.md` di folder ini ditulis ulang oleh `next dev` setiap kali dijalankan:
versi Next.js di sini punya perubahan API yang berbeda dari kebiasaan lama.
Panduan resminya ada di `node_modules/next/dist/docs/`.

Dua konsekuensi yang sudah menggigit di proyek ini:

- **Pengambilan data di Server Component, bukan `useEffect`.** Berita, meta,
  dan daftar sumber diambil di `app/layout.tsx` lalu diturunkan sebagai prop
  ke `PenyediaData`. Pola `useEffect` + `setState` melanggar aturan lint
  `react-hooks/set-state-in-effect`, dan aturan itu ditegakkan (`--max-warnings=0`).
- **Render harus murni.** `Date.now()` di dalam badan render ditolak lint.
  Waktu diformat sekali saat kejadian, lalu disimpan sebagai teks.

## Struktur

```
src/
├── app/
│   ├── layout.tsx           # ambil data server-side, sediakan tema + store
│   ├── page.tsx             # dashboard: globe, filter, daftar, ringkasan, chart
│   ├── tentang-data/        # halaman transparansi (brief bagian 4)
│   └── admin/               # login + panel admin (brief bagian 8-9)
├── components/              # GlobeView, NewsList, NewsDetail, Charts, ui
└── lib/
    ├── api.ts               # klien backend untuk Server Component (cache 5 menit)
    ├── api-admin.ts         # klien bertoken untuk panel admin (tanpa cache)
    ├── store.tsx            # context: berita, meta, sumber, sesi admin
    ├── mock-data.ts         # data ACUAN (label matra/bentuk, 11 negara) — bukan dummy
    ├── theme.tsx            # terang/gelap/sistem, tanpa kedipan saat muat
    └── types.ts             # tipe domain; nilainya mengikuti backend apa adanya
```

`mock-data.ts` namanya menyesatkan dan sengaja belum diganti supaya riwayat
git-nya mudah diikuti. Isinya bukan lagi berita dummy — hanya label tampilan,
daftar 11 negara beserta id poligon world-atlas, dan rentang tanggal acuan.

## Nilai vs label

Nilai matra dan bentuk kerja sama dikirim ke API dalam huruf kecil berstrip
(`lintas-matra`, `pengadaan-alutsista`). Teks yang dibaca manusia ada di
`LABEL_MATRA` dan `LABEL_BENTUK`. Keduanya dipisah karena pernah tercampur:
slug mentah sempat bocor ke layar sebagai teks yang dibaca pengguna.

## Verifikasi

```powershell
npx tsc --noEmit
npx eslint src --max-warnings=0
```

Belum ada test suite otomatis di repo ini. Pengujian antarmuka dilakukan
manual dan lewat skrip Playwright sekali pakai yang tidak ikut di-commit.
