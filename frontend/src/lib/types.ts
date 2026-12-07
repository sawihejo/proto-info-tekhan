/**
 * Nilai matra mengikuti backend apa adanya (huruf kecil), BUKAN label tampilan.
 *
 * Doktrin TNI: matra HANYA berarti tiga angkatan. Sebelumnya "siber" dan
 * "lintas-matra" disamakan sebagai matra keempat/kelima, kelemahan
 * konseptual yang melemahkan ketepatan istilah di laporan. Dipisah jadi
 * `Matra` (3 nilai) + `KategoriTambahan` (non-matra, di bawah).
 * "Antariksa" DIBUANG, brief §2 mengeluarkannya dari cakupan sejak awal;
 * keberadaannya di versi lama adalah sisa yang tidak pernah dipakai backend.
 *
 * Label yang enak dibaca ada di LABEL_MATRA (mock-data.ts), dipisah supaya
 * nilai yang dikirim/diterima API tidak pernah tercampur dengan teks tampilan.
 */
export type Matra = "darat" | "laut" | "udara";

/**
 * Kategori non-doktrinal, BUKAN matra. "siber": domain siber, tidak
 * terikat satu angkatan. "lintas-matra": operasi/latihan gabungan SUNGGUH
 * melibatkan >=2 angkatan sekaligus (checkpoint evaluasi Siklus 1 menemukan
 * model memaksakan salah satu dari 4 matra untuk berita lintas-domain, lihat
 * AI/summarizer/schema.py, nilai ini yang lahir dari temuan itu).
 * "kebijakan-umum": berita kebijakan/anggaran/perjanjian/industri
 * pertahanan tanpa domain operasional spesifik, dulu tercampur ke
 * "lintas-matra", dipisah supaya "lintas-matra" khusus operasi gabungan
 * genuin.
 */
export type KategoriTambahan = "siber" | "lintas-matra" | "kebijakan-umum";

export type TierSumber = "Resmi" | "Spesialis Pertahanan" | "Media Umum";

/** Asal input berita, dibedakan agar transparan ke viewer (brief v2 §4). */
export type AsalInput = "crawler" | "admin_input";

/**
 * Bentuk kerja sama militer yang masuk kriteria inklusi (brief v2 §2).
 * "internal" dipakai untuk berita pengembangan alutsista domestik suatu negara
 * yang bukan hasil kerja sama bilateral.
 */
export type BentukKerjaSama =
  | "latihan-bersama"
  | "pengadaan-alutsista"
  | "perjanjian-pertahanan"
  | "pengembangan-domestik"
  | "lainnya";

export interface Negara {
  /** id numerik sesuai world-atlas (dipakai untuk pencocokan poligon peta) */
  id: string;
  /** ISO alpha-3 */
  kode: string;
  nama: string;
  lat: number;
  lng: number;
  /** ringkasan konteks kerja sama militer dengan Indonesia */
  konteks: string;
}

export interface Ringkasan {
  /** Field individual, disimpan untuk evaluasi rubrik, bukan tampilan utama. */
  what: string;
  who: string;
  when: string;
  where: string;
  why: string;
  how: string;
  /**
   * TEKS UTAMA yang ditampilkan ke user (1-2 paragraf padu).
   * Dulu bernama `ringkasan_paragraf`; brief §6 mengganti namanya menjadi
   * `ringkasan_inti` untuk menandai pergeseran dari 5W1H mekanis ke ringkasan
   * yang menjelaskan inti & signifikansi. Backend sudah memakai nama baru.
   */
  ringkasan_inti: string;
  model_versi: string;
  dihasilkan_pada: string;
}

export interface Berita {
  id: string;
  judul: string;
  url: string;
  nama_media: string;
  tier: TierSumber;
  /** Jejak kata kunci yang memicu filter negara, transparansi (brief §4). */
  catatan_filter?: string | null;
  tanggal_terbit: string; // ISO date (YYYY-MM-DD)
  tanggal_crawl: string;
  bahasa: string;
  /** negara pelaku utama, memetakan berita_negara(role: "pelaku") */
  negara_kode: string;
  /** negara lain yang terlibat, memetakan berita_negara(role: "terlibat") */
  negara_terlibat: string[];
  role: "pelaku" | "terlibat";
  /** matra final (darat/laut/udara), label admin bila diinput manual,
   * keluaran AI bila dari crawler. null bila berita ini masuk kategori
   * tambahan (lihat `kategori_tambahan`), TEPAT SATU dari matra/
   * kategori_tambahan terisi, mengikuti constraint database. */
  matra: Matra | null;
  /**
   * Prediksi matra dari pipeline AI. Disimpan terpisah saat admin memberi label
   * sendiri, agar pasangan (label, prediksi) dapat dipakai menyusun confusion
   * matrix pada tahap evaluasi.
   */
  matra_ai?: Matra;
  /** Kategori non-doktrinal (siber/lintas-matra/kebijakan-umum), BUKAN
   * matra, null bila berita ini punya matra doktrinal (lihat `matra`). */
  kategori_tambahan: KategoriTambahan | null;
  kategori_tambahan_ai?: KategoriTambahan;
  bentuk: BentukKerjaSama;
  /** confidence pipeline AI atas `matra_ai` (atau `matra` bila keduanya sama) */
  confidence: number;
  entitas: string[];
  asal_input: AsalInput;
  /** username admin penginput; null bila berasal dari crawler */
  ditambahkan_oleh: string | null;
  ringkasan: Ringkasan;
  /** Retensi data (brief keamanan sesi & retensi data, 29 September 2026):
   * null = teks penuh masih ada di server; terisi = sudah diarsipkan
   * (crawler/retensi.py), hanya memengaruhi kemampuan proses-ulang AI,
   * BUKAN field yang ditampilkan di sini (ringkasan_inti dkk sudah
   * tersimpan permanen sebelum teksnya dikosongkan). */
  teks_diarsipkan_pada: string | null;
}

export interface Filters {
  dari: string;
  sampai: string;
  matra: Matra[];
  kategoriTambahan: KategoriTambahan[];
  negara: string[];
}

/** Satu baris ranking panel monitoring mingguan: alutsista + frekuensi sebut. */
export interface TopAlutsista {
  nama: string;
  jumlah: number;
}

/** Rincian laporan mingguan untuk SATU matra ATAU SATU kategori tambahan
 * (bentuknya identik untuk keduanya). `ringkasan_ai`/`top_alutsista` di
 * sini adalah simpulan kategori itu saja, bukan turunan dari field global
 * bernama sama pada `LaporanMingguan` (yang itu roll-up keseluruhan). */
export interface LaporanMatra {
  jumlah_berita: number;
  top_alutsista: TopAlutsista[];
  ringkasan_ai: string | null;
  saran_ai: string[] | null;
  status: "selesai" | "gagal";
  catatan_status: string | null;
}

/** Laporan mingguan (panel monitoring), dibuat job terjadwal Senin pagi,
 * dihitung dari `tanggal_terbit`, bukan `tanggal_crawl`.
 *
 * `ringkasan_ai`/`saran_ai` di sini adalah ROLL-UP: disintesis dari TIGA
 * ringkasan `per_matra[matra].ringkasan_ai` PLUS tiga ringkasan
 * `per_kategori_tambahan[kategori].ringkasan_ai` (enam total), bukan lagi
 * dari sampel mentah artikel terbaru. Kedua dict bisa kosong pada arsip
 * lama (sebelum fitur per-kategori ada), selalu cek keberadaan kuncinya
 * sebelum membaca, jangan asumsikan semua kategori selalu ada. */
export interface LaporanMingguan {
  periode_mulai: string; // ISO date, Senin
  periode_selesai: string; // ISO date, Minggu
  jumlah_berita: number;
  top_alutsista: TopAlutsista[];
  per_matra: Partial<Record<Matra, LaporanMatra>>;
  per_kategori_tambahan: Partial<Record<KategoriTambahan, LaporanMatra>>;
  ringkasan_ai: string | null;
  saran_ai: string[] | null;
  status: "selesai" | "gagal";
  catatan_status: string | null;
  dibuat_pada: string;
}

/** Bentuk ringkas untuk daftar arsip minggu-minggu lalu. */
export interface LaporanMingguanRingkas {
  periode_mulai: string;
  periode_selesai: string;
  jumlah_berita: number;
  status: "selesai" | "gagal";
}

/** Negara ringkas untuk opsi filter tren mingguan, bukan tampilan globe. */
export interface NegaraSingkat {
  kode: string;
  nama: string;
}

/** Satu titik chart tren mingguan: total DAN rincian per negara pelaku. */
export interface TitikTrenNegara {
  periode_mulai: string;
  total: number;
  per_negara: Record<string, number>;
}

/** Tren mingguan per negara. `negara` hanya berisi negara yang benar-benar
 * punya berita pada rentang minggu yang diminta, dipakai sebagai opsi filter. */
export interface TrenNegara {
  titik: TitikTrenNegara[];
  negara: NegaraSingkat[];
}

export type Peran = "pengguna" | "pengelola" | "admin";

/**
 * Sesi login. TIDAK memuat token (langkah B, login wajib): token disimpan
 * sebagai cookie httpOnly di origin Next.js (lib/sesi-server.ts,
 * app/api/sesi/route.ts) dan tidak pernah sampai ke JavaScript sisi klien.
 * Field ini murni untuk tampilan (nama, peran) dan pemeriksaan hak akses
 * di komponen.
 */
export interface Sesi {
  username: string;
  role: Peran;
}
