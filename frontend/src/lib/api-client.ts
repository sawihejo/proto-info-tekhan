/**
 * Fungsi API yang dipanggil dari KOMPONEN CLIENT (browser), dipisah dari
 * lib/api.ts karena alasan sempit tapi keras: lib/api.ts mengimpor
 * lib/sesi-server.ts (next/headers) untuk memasang token ke permintaan
 * Server Component, dan Next.js menolak build kalau modul yang bergantung
 * pada next/headers ikut ter-bundle ke Client Component mana pun, walau
 * fungsi yang dipakai klien sendiri tidak menyentuh next/headers sama
 * sekali. Jadi dua fungsi di sini (dipakai PanelMingguan.tsx, "use client")
 * TIDAK BOLEH tinggal di lib/api.ts, harus di modul terpisah yang tidak
 * mengimpor apa pun dari sesi-server.ts.
 *
 * Keduanya lewat /api/teruskan (bukan langsung ke backend): sejak login
 * wajib, komponen client tidak lagi punya akses ke token (cookie httpOnly),
 * jadi permintaan dari klien harus lewat route handler penerus yang
 * membaca cookie di server. Pola sama dengan lib/api-admin.ts.
 */

import { type BeritaApi, keBerita } from "./berita-map";
import type { Berita, LaporanMingguan, LaporanMingguanRingkas } from "./types";

/** Batas baris yang DIMUAT per permintaan berita satu rentang tanggal.
 * Ini batas muat, bukan batas data: jumlah tersimpan selalu diambil terpisah
 * (/api/berita/jumlah) dan disandingkan di layar, jadi pemotongan terlihat. */
export const BATAS_BERITA_PERIODE = 1000;

/** Berapa minggu arsip laporan yang bisa dipilih di pemilih periode (batas
 * atas backend untuk /api/mingguan/riwayat). */
export const MINGGU_RIWAYAT_BAWAAN = 52;

export interface BeritaPeriode {
  berita: Berita[];
  /** Jumlah berita layak tampil yang TERSIMPAN pada rentang itu. */
  jumlah: number;
}

/** Berapa minggu ke belakang yang diambil untuk chart tren. Diekspor karena
 * PanelMingguan menuliskan angkanya sebagai teks ("12 minggu terakhir"), dan
 * dua salinan angka yang sama akan berbeda diam-diam begitu salah satu diubah.
 * lib/api.ts (ambilTrenNegara, Server Component) mengimpor konstanta ini
 * dari sini, bukan sebaliknya, arah impor satu jurusan supaya modul ini
 * tetap tidak pernah butuh apa pun dari lib/api.ts atau sesi-server.ts. */
export const MINGGU_TREN_BAWAAN = 12;

/** Berita satu rentang tanggal (inklusif) plus jumlah yang tersimpan. Dipakai
 * pemilih periode di Monitoring dan filter tanggal di Peta Berita, supaya
 * rentang lama dimuat dari backend alih-alih disaring dari 300 berita terbaru. */
export async function ambilBeritaPeriode(
  dari: string,
  sampai: string,
): Promise<BeritaPeriode> {
  const rentang = `dari=${dari}&sampai=${sampai}`;
  const [resDaftar, resJumlah] = await Promise.all([
    fetch(`/api/teruskan/berita?${rentang}&batas=${BATAS_BERITA_PERIODE}`, {
      cache: "no-store",
    }),
    fetch(`/api/teruskan/berita/jumlah?${rentang}`, { cache: "no-store" }),
  ]);
  if (!resDaftar.ok) {
    throw new Error(`API /api/berita gagal: ${resDaftar.status}`);
  }
  if (!resJumlah.ok) {
    throw new Error(`API /api/berita/jumlah gagal: ${resJumlah.status}`);
  }
  const daftar = (await resDaftar.json()) as BeritaApi[];
  const { jumlah } = (await resJumlah.json()) as { jumlah: number };
  return {
    berita: daftar
      .map(keBerita)
      .sort((a, b) => b.tanggal_terbit.localeCompare(a.tanggal_terbit)),
    jumlah,
  };
}

export async function ambilRiwayatMingguan(
  batas = MINGGU_RIWAYAT_BAWAAN,
): Promise<LaporanMingguanRingkas[]> {
  const res = await fetch(`/api/teruskan/mingguan/riwayat?batas=${batas}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`API /api/mingguan/riwayat gagal: ${res.status}`);
  }
  return (await res.json()) as LaporanMingguanRingkas[];
}

/** Dipanggil saat user memilih periode dari arsip di PanelMingguan.tsx. */
export async function ambilLaporanMingguan(
  periodeMulai: string,
): Promise<LaporanMingguan> {
  const res = await fetch(`/api/teruskan/mingguan/${periodeMulai}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`API /api/mingguan/${periodeMulai} gagal: ${res.status}`);
  }
  return (await res.json()) as LaporanMingguan;
}
