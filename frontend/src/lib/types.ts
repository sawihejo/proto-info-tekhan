/**
 * Nilai matra mengikuti backend apa adanya (huruf kecil), BUKAN label tampilan.
 *
 * Dua perbedaan dari versi awal frontend, keduanya disengaja:
 * - "Antariksa" DIBUANG — brief §2 mengeluarkannya dari cakupan sejak awal;
 *   keberadaannya di sini adalah sisa yang tidak pernah dipakai backend.
 * - "lintas-matra" DITAMBAHKAN — checkpoint evaluasi Iterasi 1 menemukan model
 *   memaksakan salah satu dari 4 matra untuk berita lintas-domain, lalu
 *   mengarang alasannya. Lihat AI/summarizer/schema.py.
 *
 * Label yang enak dibaca ada di LABEL_MATRA (mock-data.ts) — dipisah supaya
 * nilai yang dikirim/diterima API tidak pernah tercampur dengan teks tampilan.
 */
export type Matra = "darat" | "laut" | "udara" | "siber" | "lintas-matra";

export type TierSumber = "Resmi" | "Spesialis Pertahanan" | "Media Umum";

/** Asal input berita — dibedakan agar transparan ke viewer (brief v2 §4). */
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
  /** id numerik sesuai world-atlas (dipakai untuk pencocokan poligon globe) */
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
  /** Field individual — disimpan untuk evaluasi rubrik, bukan tampilan utama. */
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
  /** Jejak kata kunci yang memicu filter negara — transparansi (brief §4). */
  catatan_filter?: string | null;
  tanggal_terbit: string; // ISO date (YYYY-MM-DD)
  tanggal_crawl: string;
  bahasa: string;
  /** negara pelaku utama — memetakan berita_negara(role: "pelaku") */
  negara_kode: string;
  /** negara lain yang terlibat — memetakan berita_negara(role: "terlibat") */
  negara_terlibat: string[];
  role: "pelaku" | "terlibat";
  /** matra final — label admin bila diinput manual, keluaran AI bila dari crawler */
  matra: Matra;
  /**
   * Prediksi matra dari pipeline AI. Disimpan terpisah saat admin memberi label
   * sendiri, agar pasangan (label, prediksi) dapat dipakai menyusun confusion
   * matrix pada tahap evaluasi.
   */
  matra_ai?: Matra;
  bentuk: BentukKerjaSama;
  /** confidence pipeline AI atas `matra_ai` (atau `matra` bila keduanya sama) */
  confidence: number;
  entitas: string[];
  asal_input: AsalInput;
  /** username admin penginput; null bila berasal dari crawler */
  ditambahkan_oleh: string | null;
  ringkasan: Ringkasan;
}

export interface Filters {
  dari: string;
  sampai: string;
  matra: Matra[];
  negara: string[];
}

export interface SesiAdmin {
  username: string;
  role: "admin";
  /** token tiruan — prototipe frontend belum terhubung ke JWT backend */
  token: string;
  masuk_pada: string;
}
