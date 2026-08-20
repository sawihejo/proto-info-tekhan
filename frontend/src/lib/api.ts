/**
 * Klien API backend — SATU-SATUNYA tempat frontend menyentuh jaringan.
 *
 * Dipanggil dari Server Component (lihat app/page.tsx), bukan dari Client
 * Component lewat useEffect. Alasannya dua:
 *
 * 1. Panduan Next.js 16 (node_modules/next/dist/docs/.../06-fetching-data.md)
 *    mengarahkan pengambilan data di Server Component, atau `use`/SWR bila
 *    memang harus di klien — bukan useEffect+setState.
 * 2. Pola useEffect+setState melanggar aturan lint `react-hooks/set-state-in-
 *    effect` yang sudah kita hindari saat menggarap tema di Iterasi 3.
 *
 * Bentuk data yang dikembalikan backend sengaja SUDAH DIRATAKAN, jadi di sini
 * tidak ada logika join — hanya pemetaan nama field dan penyesuaian tipe.
 */

import type { AsalInput, Berita, Matra, TierSumber } from "./types";

const BASIS =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

/** Bentuk mentah dari backend — dipisah dari tipe domain frontend supaya
 * perubahan di API terlihat sebagai error tipe di satu tempat, bukan menyebar. */
interface BeritaApi {
  id: number;
  judul: string;
  url: string;
  tanggal_terbit: string | null;
  tanggal_crawl: string;
  bahasa: string | null;
  nama_media: string | null;
  tier: string | null;
  negara_kode: string | null;
  negara_terlibat: string[];
  matra: string | null;
  bentuk: string | null;
  confidence: number | null;
  relevan: boolean | null;
  matra_ai: string | null;
  asal_input: string;
  ditambahkan_oleh: string | null;
  entitas: string[];
  catatan_filter?: string | null;
  ringkasan?: {
    what: string | null;
    who: string | null;
    when: string | null;
    where: string | null;
    why: string | null;
    how: string | null;
    ringkasan_inti: string;
    model_versi: string;
    dihasilkan_pada: string;
  } | null;
}

export interface NegaraApi {
  kode: string;
  nama: string;
  lat: number;
  lng: number;
  konteks: string | null;
}

export interface SumberApi {
  nama_media: string;
  tier_kredibilitas: string;
  negara_asal: string | null;
  url_rss: string | null;
  robots_dicek_pada: string | null;
  catatan_kepatuhan: string | null;
  jumlah_berita: number;
}

export interface MetaApi {
  total_berita: number;
  total_sumber: number;
  crawl_terakhir: string | null;
  rentang_terbit: { dari: string | null; sampai: string | null };
  per_status_ai: Record<string, number>;
  per_asal_input: Record<string, number>;
  model_versi_terpakai: string[];
}

/**
 * Data berubah sekali sehari (crawler harian), jadi cache 5 menit sudah
 * memadai dan menghindari membombardir backend saat pengguna berpindah
 * halaman. `no-store` akan membuat setiap navigasi memicu query DB penuh.
 */
const REVALIDASI = { next: { revalidate: 300 } } as const;

async function ambil<T>(jalur: string): Promise<T> {
  const res = await fetch(`${BASIS}${jalur}`, REVALIDASI);
  if (!res.ok) {
    throw new Error(`API ${jalur} gagal: ${res.status} ${res.statusText}`);
  }
  return (await res.json()) as T;
}

/** Ubah bentuk API menjadi tipe domain frontend.
 *
 * Diekspor (dengan nama lebih panjang) karena lib/api-admin.ts memanggil
 * endpoint yang sama tanpa cache dan harus menghasilkan bentuk yang persis
 * sama — dua pemeta terpisah akan berbeda diam-diam begitu API berubah.
 */
export function keBeritaDariApi(b: unknown): Berita {
  return keBerita(b as BeritaApi);
}

function keBerita(b: BeritaApi): Berita {
  return {
    id: String(b.id),
    judul: b.judul,
    url: b.url,
    nama_media: b.nama_media ?? "Tidak diketahui",
    tier: (b.tier as TierSumber) ?? "Media Umum",
    catatan_filter: b.catatan_filter ?? null,
    // Berita tanpa tanggal terbit tetap ditampilkan, memakai tanggal crawl
    // sebagai pengganti — membuangnya berarti kehilangan berita hanya karena
    // feed sumbernya tidak menyertakan tanggal.
    tanggal_terbit: (b.tanggal_terbit ?? b.tanggal_crawl).slice(0, 10),
    tanggal_crawl: b.tanggal_crawl.slice(0, 10),
    bahasa: b.bahasa ?? "en",
    negara_kode: b.negara_kode ?? "IDN",
    negara_terlibat: b.negara_terlibat,
    role: "pelaku",
    matra: (b.matra as Matra) ?? "lintas-matra",
    matra_ai: (b.matra_ai as Matra) ?? undefined,
    bentuk: (b.bentuk as Berita["bentuk"]) ?? "lainnya",
    confidence: b.confidence ?? 0,
    entitas: b.entitas,
    asal_input: b.asal_input as AsalInput,
    ditambahkan_oleh: b.ditambahkan_oleh ?? null,
    ringkasan: {
      what: b.ringkasan?.what ?? "",
      who: b.ringkasan?.who ?? "",
      when: b.ringkasan?.when ?? "",
      where: b.ringkasan?.where ?? "",
      why: b.ringkasan?.why ?? "",
      how: b.ringkasan?.how ?? "",
      ringkasan_inti: b.ringkasan?.ringkasan_inti ?? "",
      model_versi: b.ringkasan?.model_versi ?? "",
      dihasilkan_pada: b.ringkasan?.dihasilkan_pada ?? b.tanggal_crawl,
    },
  };
}

export async function ambilBerita(batas = 300): Promise<Berita[]> {
  const data = await ambil<BeritaApi[]>(`/api/berita?batas=${batas}`);
  return data.map(keBerita);
}

export async function ambilDetailBerita(id: string): Promise<Berita> {
  return keBerita(await ambil<BeritaApi>(`/api/berita/${id}`));
}

export async function ambilNegara(): Promise<NegaraApi[]> {
  return ambil<NegaraApi[]>("/api/negara");
}

export async function ambilSumber(): Promise<SumberApi[]> {
  return ambil<SumberApi[]>("/api/sumber");
}

export async function ambilMeta(): Promise<MetaApi> {
  return ambil<MetaApi>("/api/meta");
}

/**
 * Bungkus pengambilan data agar halaman tetap tampil saat backend mati.
 *
 * Dashboard yang gagal total hanya karena API belum menyala membuat
 * pengembangan frontend bergantung pada backend yang hidup — dan saat demo,
 * layar error putih jauh lebih buruk daripada dashboard kosong yang jujur
 * mengatakan datanya belum termuat.
 */
export async function ambilAman<T>(
  janji: Promise<T>,
  cadangan: T,
): Promise<{ data: T; galat: string | null }> {
  try {
    return { data: await janji, galat: null };
  } catch (e) {
    return { data: cadangan, galat: e instanceof Error ? e.message : String(e) };
  }
}
