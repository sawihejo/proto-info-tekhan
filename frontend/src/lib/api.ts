/**
 * Klien API backend, SATU-SATUNYA tempat frontend menyentuh jaringan.
 *
 * Dipanggil dari Server Component (lihat app/page.tsx), bukan dari Client
 * Component lewat useEffect. Alasannya dua:
 *
 * 1. Panduan Next.js 16 (node_modules/next/dist/docs/.../06-fetching-data.md)
 *    mengarahkan pengambilan data di Server Component, atau `use`/SWR bila
 *    memang harus di klien, bukan useEffect+setState.
 * 2. Pola useEffect+setState melanggar aturan lint `react-hooks/set-state-in-
 *    effect` yang sudah kita hindari saat menggarap tema di Siklus 3.
 *
 * Bentuk data yang dikembalikan backend sengaja SUDAH DIRATAKAN, jadi di sini
 * tidak ada logika join, hanya pemetaan nama field dan penyesuaian tipe.
 */

import type { Berita, LaporanMingguan, TrenNegara } from "./types";
import {
  BATAS_BERITA_PERIODE,
  type BeritaPeriode,
  MINGGU_TREN_BAWAAN,
} from "./api-client";
import { type BeritaApi, keBerita } from "./berita-map";
import { ambilTokenServer } from "./sesi-server";

const BASIS =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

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
  /** Retensi data (brief keamanan sesi & retensi data, 29 September 2026):
   * jumlah berita yang teks penuhnya sudah dikosongkan crawler/retensi.py. */
  total_teks_diarsipkan: number;
}

/**
 * Data berubah sekali sehari (crawler harian), jadi cache 5 menit sudah
 * memadai dan menghindari membombardir backend saat pengguna berpindah
 * halaman. `no-store` akan membuat setiap navigasi memicu query DB penuh.
 *
 * Sejak login wajib, endpoint di bawah butuh token, cache ini kini ter-key
 * PER TOKEN (Next.js membedakan cache fetch berdasarkan seluruh opsi
 * request, termasuk header), jadi hematnya jadi per pengguna, bukan lagi
 * lintas pengguna seperti sebelum login wajib. Untuk alat internal dengan
 * segelintir akun ini masih sepadan: query DB yang sama tetap tidak diulang
 * pada navigasi berturut-turut satu pengguna dalam 5 menit.
 */
const REVALIDASI_DETIK = 300;

async function ambil<T>(jalur: string): Promise<T> {
  const token = await ambilTokenServer();
  const res = await fetch(`${BASIS}${jalur}`, {
    next: { revalidate: REVALIDASI_DETIK },
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  });
  if (!res.ok) {
    throw new Error(`API ${jalur} gagal: ${res.status} ${res.statusText}`);
  }
  return (await res.json()) as T;
}

// BeritaApi, keBerita, keBeritaDariApi pindah ke lib/berita-map.ts, lihat
// komentar di berkas itu untuk alasannya (modul ini tidak boleh ter-bundle
// ke Client Component lewat lib/api-admin.ts).
/** Jumlah berita layak tampil yang TERSIMPAN (tanpa batas baris), opsional
 * untuk satu rentang tanggal. Pasangan wajib setiap daftar berita yang
 * dipotong batas muat, supaya layar bisa menyebut "N dari M". */
export interface JumlahBeritaApi {
  jumlah: number;
  per_asal: Record<string, number>;
}

export async function ambilJumlahBerita(
  dari?: string,
  sampai?: string,
): Promise<JumlahBeritaApi> {
  const query = dari && sampai ? `?dari=${dari}&sampai=${sampai}` : "";
  return ambil<JumlahBeritaApi>(`/api/berita/jumlah${query}`);
}

/** Berita dalam satu rentang tanggal INKLUSIF beserta jumlah yang tersimpan.
 * Dipakai Monitoring (`dari`/`sampai` persis `periode_mulai`/`periode_selesai`
 * LaporanMingguan, Senin-Minggu inklusif) dan halaman Peta Berita (rentang
 * default filter). Batas muat BATAS_BERITA_PERIODE; kalau `jumlah` lebih besar
 * dari `berita.length`, pemanggil wajib menampilkannya. */
export async function ambilBeritaRentang(
  dari: string,
  sampai: string,
): Promise<BeritaPeriode> {
  const [data, { jumlah }] = await Promise.all([
    ambil<BeritaApi[]>(
      `/api/berita?dari=${dari}&sampai=${sampai}&batas=${BATAS_BERITA_PERIODE}`,
    ),
    ambilJumlahBerita(dari, sampai),
  ]);
  return { berita: data.map(keBerita), jumlah };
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
 * Panel monitoring mingguan, laporan sudah dihitung job terjadwal Senin
 * pagi (`backend/crawler/laporan_mingguan.py`), jadi endpoint di sini
 * murni membaca, tidak memicu pemrosesan AI apa pun.
 */
export async function ambilLaporanMingguanTerbaru(): Promise<LaporanMingguan | null> {
  try {
    return await ambil<LaporanMingguan>("/api/mingguan/terbaru");
  } catch {
    // 404 wajar sebelum job mingguan pertama pernah jalan, bukan galat.
    return null;
  }
}

// MINGGU_TREN_BAWAAN, ambilRiwayatMingguan, dan ambilLaporanMingguan pindah
// ke lib/api-client.ts (dipakai PanelMingguan.tsx, "use client"), lihat
// komentar di berkas itu untuk alasannya (next/headers tidak boleh
// ter-bundle ke Client Component).
export async function ambilTrenNegara(
  minggu: number = MINGGU_TREN_BAWAAN,
): Promise<TrenNegara> {
  return ambil<TrenNegara>(`/api/mingguan/tren-negara?minggu=${minggu}`);
}

/**
 * Bungkus pengambilan data agar halaman tetap tampil saat backend mati.
 *
 * Dashboard yang gagal total hanya karena API belum menyala membuat
 * pengembangan frontend bergantung pada backend yang hidup, dan saat demo,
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
