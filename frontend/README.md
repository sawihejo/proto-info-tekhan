# Frontend — Dashboard Berita Teknologi Pertahanan

Next.js 16 (App Router) + React 19 + Tailwind 4. Menampilkan berita yang sudah
dikumpulkan crawler dan diringkas AI, lewat peta dunia 2D interaktif, filter, dan
panel admin.

```powershell
npm install
npm run dev        # http://localhost:3000
```

Backend harus hidup di `http://localhost:8000` (atur lewat `NEXT_PUBLIC_API_URL`
kalau berbeda). Kalau backend mati, dashboard tetap tampil dengan pemberitahuan
bahwa datanya tidak termuat — bukan layar kosong tanpa penjelasan (kecuali saat
belum login sama sekali, lihat "Login wajib" di bawah).

## Peta 2D, bukan globe 3D

Halaman Peta Berita menampilkan sebaran negara lewat **peta SVG 2D**
(proyeksi Equal Earth, `d3-geo` + `topojson-client`) dengan heatmap warna per
negara — bukan globe 3D. Alasannya murni performa: globe 3D butuh render
loop (`requestAnimationFrame`) yang terus jalan walau tidak terlihat di
layar, dan menuntun dependensi WebGL besar yang tidak diperlukan untuk
menampilkan data statistik per negara. Peta 2D tidak beranimasi di luar
bidang pandang dan menghapus seluruh dependensi WebGL dari bundle — bagian
dari penurunan ukuran JavaScript statis dari 3,1 MB menjadi 1,3 MB (-58%).
Peta ini statis (tanpa zoom/pan), keputusan sadar demi kesederhanaan.

## Login wajib

Seluruh dashboard (termasuk `/`, `/peta-berita`, `/tentang-data`) mensyaratkan
akun sejak login wajib diterapkan — bukan cuma panel admin seperti sebelumnya.
Tiga peran: **pengguna** (baca saja), **pengelola** (kelola berita), **admin**
(semua itu + hapus permanen + Kelola Akun).

- `/masuk` — halaman login untuk SEMUA peran (menggantikan `/admin/login`
  lama, yang khusus admin).
- `/admin` — panel kelola berita, peran pengelola & admin.
- `/admin/akun` — kelola akun (tambah, ubah peran, nonaktifkan, reset kata
  sandi), peran admin saja.
- `src/proxy.ts` — gerbang cepat yang memeriksa cookie sesi ADA atau tidak
  (bukan batas keamanan; batas sesungguhnya ada di backend). Next.js 16
  mengganti konvensi `middleware.ts` menjadi `proxy.ts` — JANGAN membuat
  `middleware.ts`, tidak akan berjalan (lihat
  `node_modules/next/dist/docs/.../file-conventions/middleware.md`).
- Token disimpan sebagai **cookie httpOnly** (bukan localStorage): route
  handler `app/api/sesi/` dan `app/api/teruskan/[...jalur]/` menaruh dan
  membaca cookie di server, JavaScript di peramban tidak pernah menyentuh
  token. Rincian file terkait ada di "Struktur" di bawah.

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

Tiga halaman dashboard, masing-masing mengambil datanya sendiri di Server
Component (bukan satu context data bersama di root) supaya navigasi antar
halaman tidak ikut menembak API yang tidak dipakainya:

```
src/
├── app/
│   ├── layout.tsx            # tema + provider sesi, tanpa pengambilan data curah
│   ├── page.tsx               # Monitoring (/): panel mingguan AI + tren, ranking alutsista
│   ├── peta-berita/            # Peta Berita: peta 2D + filter + daftar berita + 3 chart
│   ├── tentang-data/           # halaman transparansi: sumber, status robots.txt
│   ├── masuk/                  # login (semua peran)
│   ├── admin/                  # panel kelola berita (peran pengelola & admin)
│   │   └── akun/                # kelola akun (peran admin saja)
│   └── api/
│       ├── sesi/                 # route handler login/logout, set cookie httpOnly
│       └── teruskan/[...jalur]/  # penerus terautentikasi ke backend
├── components/                # PetaDunia, PetaBerita, PanelMingguan, NewsList,
│                               # NewsDetail, Charts(+Lazy), FilterBar, KelolaAkun, ui
├── lib/
│   ├── api.ts                 # klien backend untuk Server Component (cache 5 menit)
│   ├── api-admin.ts           # klien bertoken untuk panel admin (tanpa cache)
│   ├── api-client.ts          # terpisah dari api.ts agar next/headers tidak ikut bundle ke Client Component
│   ├── sesi-server.ts         # satu-satunya tempat cookie sesi dibaca
│   ├── sesi.tsx               # context sesi sisi klien (peran, username)
│   ├── berita-map.ts          # pemetaan data berita -> bentuk yang dipakai peta
│   ├── mock-data.ts           # data ACUAN (label matra/bentuk, 11 negara) — bukan dummy
│   ├── theme.tsx              # terang/gelap/sistem, tanpa kedipan saat muat
│   └── types.ts               # tipe domain; nilainya mengikuti backend apa adanya
└── proxy.ts                   # gerbang cepat: cek cookie sesi ADA/tidak (bukan batas keamanan)
```

`mock-data.ts` namanya menyesatkan dan sengaja belum diganti supaya riwayat
git-nya mudah diikuti. Isinya bukan lagi berita dummy — hanya label tampilan,
daftar 11 negara beserta id poligon peta, dan rentang tanggal acuan.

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
