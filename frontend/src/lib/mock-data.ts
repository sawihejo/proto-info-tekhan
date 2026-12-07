/**
 * Data ACUAN, bukan data dummy lagi.
 *
 * Berita contoh yang dulu ada di sini sudah dihapus, dashboard kini membaca
 * berita sungguhan dari backend lewat lib/api.ts. Yang tersisa hanyalah acuan
 * yang memang milik frontend:
 *
 * - Daftar matra & bentuk beserta labelnya (nilainya cermin backend).
 * - NEGARA: 11 negara brief §3 lengkap dengan `id` poligon world-atlas. `id`
 *   itu detail render milik peta 2D (PetaDunia.tsx, dulu react-globe.gl),
 *   bukan fakta tentang negaranya, jadi sengaja TIDAK disimpan di database
 *   (lihat app/models.py). Backend baru memantau 5 dari 11; sisanya tetap
 *   di sini supaya peta tetap bisa menggambar seluruh negara cakupan
 *   walau belum ada beritanya.
 */
import type { BentukKerjaSama, KategoriTambahan, Matra, Negara } from "./types";

/** Matra doktrinal TNI, hanya tiga angkatan. Lihat lib/types.ts untuk
 * alasan pemisahan dari KATEGORI_TAMBAHAN_LIST. */
export const MATRA_LIST: Matra[] = ["darat", "laut", "udara"];

/** Kategori non-doktrinal, BUKAN matra, siber/lintas-matra/kebijakan-umum. */
export const KATEGORI_TAMBAHAN_LIST: KategoriTambahan[] = [
  "siber",
  "lintas-matra",
  "kebijakan-umum",
];

export const BENTUK_LIST: BentukKerjaSama[] = [
  "latihan-bersama",
  "pengadaan-alutsista",
  "perjanjian-pertahanan",
  "pengembangan-domestik",
  "lainnya",
];

/* Nilai (dikirim ke/dari API) dipisah dari label (dibaca manusia). Menyatukan
 * keduanya berarti mengubah teks tampilan diam-diam memutus filter API. */
export const LABEL_MATRA: Record<Matra, string> = {
  darat: "Darat",
  laut: "Laut",
  udara: "Udara",
};

export const LABEL_KATEGORI_TAMBAHAN: Record<KategoriTambahan, string> = {
  siber: "Siber",
  "lintas-matra": "Lintas-matra",
  "kebijakan-umum": "Kebijakan/Umum",
};

/** Label satu badge untuk matra ATAU kategori tambahan suatu berita, TEPAT
 * SATU dari keduanya terisi (mengikuti constraint database), jadi tinggal
 * baca yang tidak null. Dipakai di badge NewsList/NewsDetail/
 * DaftarBeritaMingguan/admin agar tidak menduplikasi ternary yang sama di
 * tiap tempat. */
export function labelKlasifikasiOperasi(b: {
  matra: Matra | null;
  kategori_tambahan: KategoriTambahan | null;
}): string {
  if (b.matra) return LABEL_MATRA[b.matra];
  if (b.kategori_tambahan) return LABEL_KATEGORI_TAMBAHAN[b.kategori_tambahan];
  return "Belum diklasifikasi";
}

interface BeritaKlasifikasi {
  matra: Matra | null;
  kategori_tambahan: KategoriTambahan | null;
  matra_ai?: Matra;
  kategori_tambahan_ai?: KategoriTambahan;
}

/** Label prediksi AI ASLI (sebelum koreksi admin, kalau ada), matra_ai
 * atau kategori_tambahan_ai, mana pun yang terisi. null bila belum pernah
 * diproses AI sama sekali. */
export function labelPrediksiAsli(b: BeritaKlasifikasi): string | null {
  if (b.matra_ai) return LABEL_MATRA[b.matra_ai];
  if (b.kategori_tambahan_ai) return LABEL_KATEGORI_TAMBAHAN[b.kategori_tambahan_ai];
  return null;
}

/** True bila label final (matra/kategori_tambahan) berbeda dari prediksi AI
 * aslinya, berarti admin pernah mengoreksi klasifikasi berita ini. */
export function prediksiAiBerbeda(b: BeritaKlasifikasi): boolean {
  const asli = b.matra_ai ?? b.kategori_tambahan_ai;
  const saatIni = b.matra ?? b.kategori_tambahan;
  return asli !== undefined && asli !== saatIni;
}

export const LABEL_BENTUK: Record<BentukKerjaSama, string> = {
  "latihan-bersama": "Latihan Bersama",
  "pengadaan-alutsista": "Pengadaan/Transfer Alutsista",
  "perjanjian-pertahanan": "Perjanjian Pertahanan",
  "pengembangan-domestik": "Pengembangan Domestik",
  lainnya: "Lainnya",
};

/**
 * Indonesia sebagai poros, ditambah 10 negara mitra kerja sama militer aktif
 * (brief v2 §3). `id` mengikuti kode numerik world-atlas untuk pencocokan
 * poligon pada peta.
 */
export const NEGARA: Negara[] = [
  {
    id: "360",
    kode: "IDN",
    nama: "Indonesia",
    lat: -2.5,
    lng: 118.0,
    konteks: "Poros analisis: pengembangan alutsista domestik dan mitra utama.",
  },
  {
    id: "840",
    kode: "USA",
    nama: "Amerika Serikat",
    lat: 39.8,
    lng: -98.6,
    konteks:
      "Major Defense Cooperation Partnership (April 2026): modernisasi, pelatihan, latihan operasional bersama.",
  },
  {
    id: "250",
    kode: "FRA",
    nama: "Prancis",
    lat: 46.6,
    lng: 2.4,
    konteks:
      "Jet tempur Rafale, kapal selam Scorpène (Naval Group dan PT PAL), MRO alutsista, produksi bersama Thales dan PT Len.",
  },
  {
    id: "792",
    kode: "TUR",
    nama: "Turki",
    lat: 39.0,
    lng: 35.2,
    konteks:
      "Jet tempur KAAN, Tank Kaplan MT (Harimau), drone Anka, modernisasi kapal selam kelas Reis.",
  },
  {
    id: "410",
    kode: "KOR",
    nama: "Korea Selatan",
    lat: 36.5,
    lng: 127.8,
    konteks:
      "Jet tempur KF-21 Boramae, produksi kapal selam (PT PAL dan Hanwha), kemitraan pertahanan-AI.",
  },
  {
    id: "643",
    kode: "RUS",
    nama: "Rusia",
    lat: 61.5,
    lng: 90.0,
    konteks:
      "Potensi akuisisi Su-57 dan sistem hanud S-400, kerja sama historis sejak era Soviet.",
  },
  {
    id: "356",
    kode: "IND",
    nama: "India",
    lat: 22.4,
    lng: 78.9,
    konteks:
      "Pengadaan rudal BrahMos sebagai bagian sistem penangkalan berlapis Indonesia.",
  },
  {
    id: "634",
    kode: "QAT",
    nama: "Qatar",
    lat: 25.3,
    lng: 51.2,
    konteks:
      "Perjanjian kerja sama strategis dengan Barzan Holdings, joint venture industri pertahanan.",
  },
  {
    id: "380",
    kode: "ITA",
    nama: "Italia",
    lat: 42.8,
    lng: 12.6,
    konteks:
      "Kapal patroli/tempur PPA (Fincantieri), pengalihan kapal induk Giuseppe Garibaldi.",
  },
  {
    id: "156",
    kode: "CHN",
    nama: "Tiongkok",
    lat: 35.9,
    lng: 104.2,
    konteks:
      "Mitra kerja sama pertahanan aktif di tengah dinamika Indo-Pasifik.",
  },
  {
    id: "036",
    kode: "AUS",
    nama: "Australia",
    lat: -25.3,
    lng: 133.8,
    konteks:
      "Latihan militer bersama rutin dan kerangka keamanan Lombok Treaty / DCA.",
  },
];

// Lookup Map tingkat modul, dibangun sekali saat impor. Sebelumnya `.find()`
// linear atas 11 entri, dipanggil per baris NewsList (sampai 300), per baris
// chart, dan per busur di peta - O(n) berulang-ulang untuk data yang tidak
// pernah berubah selama sesi. Semantik fallback (`?? NEGARA[0]`) dan tanda
// tangan fungsi tetap sama persis, jadi tidak ada pemanggil yang perlu diubah.
const PETA_NEGARA = new Map(NEGARA.map((n) => [n.kode, n]));

export const negaraByKode = (kode: string) => PETA_NEGARA.get(kode) ?? NEGARA[0];

/**
 * Nilai default filter, properti TAMPILAN, bukan fakta tentang data.
 *
 * `crawl_terakhir` dan `jumlah_sumber` yang dulu ada di sini sudah dibuang:
 * keduanya fakta tentang isi database, dan menuliskannya sebagai konstanta
 * berarti halaman "Tentang Data" bisa memajang angka yang percaya diri tapi
 * salah. Sekarang keduanya diambil dari /api/meta.
 */
export const META_DATA = {
  /** rentang utama pengumpulan data (brief §2) */
  rentang_data: { dari: "2025-01-01", sampai: "2026-12-31" },
  /** filter default tampilan dashboard (brief §2) */
  rentang_default: { dari: "2026-01-01", sampai: "2026-12-31" },
};
