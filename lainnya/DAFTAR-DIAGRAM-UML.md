# Daftar Perintah: Use Case Scenario, Activity Diagram, Sequence Diagram

> Bahan mentah untuk sesi lain (termasuk Claude Web) membuat dokumen UML
> laporan OJT. Sistem: **Web-Berita_TekMil** — dashboard monitoring berita
> teknologi pertahanan internasional. Detail sistem dan konteks lengkap ada
> di `RIWAYAT-PROYEK.md` dan `brief/PRD.md` di repo yang sama, rujuk berkas
> itu bila detail di bawah kurang.

## 0. Konteks Aktor (wajib dipakai konsisten di semua diagram)

- **Pengguna** — login wajib, hak baca saja. Melihat dashboard, peta berita,
  filter, detail berita.
- **Pengelola** — hak Pengguna + tambah berita manual, sunting berita,
  proses ulang AI.
- **Admin** — hak Pengelola + hapus berita permanen, kelola akun
  (`/admin/akun`): buat akun, ubah peran/status.
- **Sistem (Penjadwal/Scheduler)** — aktor non-manusia: crawler RSS/GDELT
  berjalan otomatis (`scheduler.py`, `pipeline_harian.py`), tanpa interaksi
  manusia langsung.
- **Model AI (Ollama lokal)** — aktor eksternal yang dipanggil sistem untuk
  klasifikasi, ekstraksi fakta, dan sintesis ringkasan.

Autentikasi: JWT via cookie httpOnly, seluruh endpoint API (kecuali
`/api/auth/login` dan `/health`) menolak akses tanpa token (401). Ini harus
tercermin sebagai precondition di setiap use case/sequence yang menyentuh
API.

---

## 1. Daftar Use Case Inti (dasar per aktor terhadap sistem)

Ini level use case diagram — satu use case boleh mewakili beberapa layar/
endpoint yang sejenis. Sesi pembuat diagram silakan pecah lebih rinci per
use case bila perlu skenario naratif (Main Flow/Alternate/Exception), tapi
jangan menambah use case baru di luar daftar ini tanpa konfirmasi.

### Pengguna (baca saja — hak dasar, dimiliki juga oleh Pengelola & Admin)
1. UC-01 Login / Logout
2. UC-02 Melihat dashboard monitoring mingguan (ringkasan per matra, tren, riwayat laporan)
3. UC-03 Melihat & memfilter peta berita (negara, matra, tanggal, sumber)
4. UC-04 Melihat detail satu berita
5. UC-05 Melihat halaman Tentang Data (metadata cakupan)

### Pengelola (tambahan di atas hak Pengguna)
6. UC-06 Menambah berita manual (masuk antrean pemrosesan AI)
7. UC-07 Memantau status/antrean pemrosesan AI
8. UC-08 Menyunting data berita
9. UC-09 Memproses ulang berita yang gagal/ditolak AI

### Admin (tambahan di atas hak Pengelola)
10. UC-10 Menghapus berita permanen
11. UC-11 Mengelola akun pengguna (buat akun, ubah peran/status)

### Sistem (Penjadwal — otomatis, tanpa UI, aktor pendukung use case Pengguna melihat data)
12. UC-12 Mengambil & menyaring berita otomatis (crawl RSS/GDELT → filter negara/topik → dedup)
13. UC-13 Memproses berita dengan AI (klasifikasi, ekstraksi fakta, sintesis ringkasan)
14. UC-14 Menyusun laporan sintesis mingguan otomatis

---

## 2. Daftar Activity Diagram (alur proses, per use case atau gabungan use case terkait)

Sebutkan **decision point** (percabangan) dan **swimlane per aktor** untuk
tiap diagram yang perlu dibuat.

1. AD-01 Alur Login (swimlane: Pengguna, Frontend/Next.js route handler, Backend Auth) — decision: kredensial valid? role apa?
2. AD-02 Alur akses halaman terproteksi (swimlane: Browser, `proxy.ts`, Backend) — decision: token ada & valid? role cukup?
3. AD-03 Alur menambah & memproses berita manual (swimlane: Pengelola, Backend Admin API, Antrean, Model AI) — decision: berhasil klasifikasi? relevan/tidak? gagal AI → retry atau berhenti?
4. AD-04 Alur proses ulang berita gagal (swimlane: Pengelola/Admin, Backend, Model AI) — decision: gagal lagi setelah 3x?
5. AD-05 Alur hapus berita (swimlane: Admin, Backend) — decision: role Admin? berita ada?
6. AD-06 Alur kelola akun — buat/ubah peran (swimlane: Admin, Backend Akun API) — decision: username unik? role valid?
7. AD-07 Alur pipeline harian otomatis end-to-end (swimlane: Penjadwal, Crawler RSS/GDELT, Filter Negara, Filter Topik, Dedup, Database) — decision: lolos filter negara? lolos filter topik (termasuk FRASA_BATAL)? duplikat?
8. AD-08 Alur pemrosesan AI dua tahap (swimlane: Backend, Model AI Ollama) — decision: klasifikasi relevan? ekstraksi valid (lolos validasi anti-halusinasi)? gagal 3x berturut-turut → hentikan batch
9. AD-09 Alur sintesis laporan mingguan per matra + roll-up (swimlane: Penjadwal/Trigger, Backend, Model AI) — decision: ada cukup data per matra? gagal satu matra → lanjut matra lain atau berhenti?
10. AD-10 Alur filter & tampilkan berita di Peta Berita (swimlane: Pengguna, Frontend, Backend) — decision: filter kosong (tampilkan semua) vs filter aktif?
11. AD-11 Alur jalur alternatif GDELT CSV/GKG manual (swimlane: Operator, CLI script, Filter Negara/Topik) — decision: GKG dipakai hanya sebagai penemu URL, seleksi tetap lewat filter proyek

---

## 3. Daftar Sequence Diagram (interaksi antar objek/komponen per waktu)

Sebutkan **lifeline** (objek yang wajib muncul di diagram) untuk tiap
skenario, urut dari yang paling penting untuk laporan OJT.

1. SD-01 Login — lifeline: Browser, Next.js Route Handler (`/api/sesi`), Backend `auth.py` (`POST /login`), Database Akun. Sertakan proses set cookie httpOnly.
2. SD-02 Request ke endpoint terproteksi tanpa token (skenario 401) — lifeline: Browser, `proxy.ts`, Backend. Tunjukkan short-circuit sebelum mencapai handler.
3. SD-03 Server Component mengambil data dashboard dengan meneruskan token — lifeline: Server Component (Next.js), Route Handler `/api/teruskan/...`, Backend `berita.py`/`mingguan.py`, Database. Tekankan token tidak pernah menyentuh JS di browser.
4. SD-04 Pengelola menambah berita manual → masuk antrean → diproses AI — lifeline: Pengelola (UI Admin), Backend `admin.py` (`POST /berita`), Antrean, Model AI Ollama (`qwen3:4b` lalu `qwen3:8b`), Database. Sertakan validasi anti-halusinasi setelah respons AI.
5. SD-05 Pengelola cek status proses berita — lifeline: UI Admin, Backend (`GET /berita/{id}/status`), Database.
6. SD-06 Proses ulang berita gagal — lifeline: Pengelola/Admin, Backend (`POST /berita/{id}/proses-ulang`), Model AI, Database.
7. SD-07 Admin hapus berita — lifeline: Admin, Backend (`DELETE /berita/{id}`), Database. Sertakan pengecekan role di tengah alur (bukan hanya di gerbang tampilan).
8. SD-08 Admin buat akun baru — lifeline: Admin, Backend `akun.py` (`POST /akun`), Database Akun.
9. SD-09 Admin ubah peran akun — lifeline: Admin, Backend (`PATCH /akun/{id}`), Database.
10. SD-10 Pengguna filter & lihat daftar berita di Peta Berita — lifeline: Pengguna, Frontend, Backend (`GET /berita?negara=&matra=&tanggal=`), Database.
11. SD-11 Pengguna buka detail berita — lifeline: Pengguna, Frontend, Backend (`GET /berita/{id}`), Database.
12. SD-12 Pengguna lihat laporan mingguan terbaru & tren — lifeline: Pengguna, Frontend, Backend `mingguan.py` (`GET /terbaru`, `GET /tren`, `GET /tren-negara`), Database.
13. SD-13 Pipeline harian otomatis (paling kompleks, jadi diagram utama laporan) — lifeline: Penjadwal (`scheduler.py`), `pipeline_harian.py`, Crawler RSS, `fetcher_artikel.py`, Filter Negara, Filter Topik, Dedup, Model AI (klasifikasi), Model AI (ekstraksi+ringkasan), Database. Sertakan cabang gagal AI (retry sampai 3x) sebagai alt/opt fragment.
14. SD-14 Sintesis laporan mingguan per matra + roll-up — lifeline: Trigger (terjadwal/manual), Backend, Model AI (dipanggil hingga 5x per matra + 1x roll-up), Database.
15. SD-15 (Opsional, tandai sebagai proses manual belum otomatis) Operator jalankan jalur GDELT CSV/GKG — lifeline: Operator, CLI Script, GDELT GKG endpoint, Filter Negara/Topik proyek, Database.

---

## 4. Instruksi Tambahan untuk Sesi Pembuat Diagram

- Prioritaskan SD-13 (pipeline harian) dan SD-04 (tambah+proses berita AI)
  sebagai diagram paling detail — ini inti nilai jual sistem.
- Semua use case yang menyentuh API wajib mencantumkan precondition
  "token JWT valid via cookie httpOnly" dan alternate flow 401.
- Untuk UC-10/AD-05/SD-07 (hapus berita) dan UC-11 (kelola akun),
  eksplisit tandai *authorization check* dilakukan di lapisan backend, bukan
  cuma disembunyikan di UI — ini poin desain yang sengaja ditonjolkan di
  proyek (lihat bagian 5b `RIWAYAT-PROYEK.md`).
- Jangan gambarkan Globe 3D — sudah dibuang, diganti peta 2D SVG
  (Equal Earth projection). Jangan gambarkan GDELT DOC API sebagai jalur
  utama otomatis — statusnya manual/CLI (AD-11/SD-15), bukan use case inti.
- Tandai UC terkait evaluasi formal (rubrik skor, confusion matrix) sebagai
  **belum diimplementasikan** bila diminta, jangan dibuat use case seolah
  sudah berjalan.
