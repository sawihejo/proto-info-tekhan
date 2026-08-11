export type Matra = "Darat" | "Laut" | "Udara" | "Siber" | "Antariksa";

export type TierSumber = "Resmi" | "Spesialis Pertahanan" | "Media Umum";

/** Asal input berita — dibedakan agar transparan ke viewer (brief v2 §4). */
export type AsalInput = "crawler" | "admin_input";

/**
 * Bentuk kerja sama militer yang masuk kriteria inklusi (brief v2 §2).
 * "internal" dipakai untuk berita pengembangan alutsista domestik suatu negara
 * yang bukan hasil kerja sama bilateral.
 */
export type BentukKerjaSama =
  | "Latihan Bersama"
  | "Pengadaan/Transfer Alutsista"
  | "Perjanjian Pertahanan"
  | "Pengembangan Domestik";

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
  /** TEKS UTAMA yang ditampilkan ke user (1-2 paragraf padu). */
  ringkasan_paragraf: string;
  model_versi: string;
  dihasilkan_pada: string;
}

export interface Berita {
  id: string;
  judul: string;
  url: string;
  nama_media: string;
  tier: TierSumber;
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
