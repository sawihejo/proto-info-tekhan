/**
 * Klien API untuk panel admin, dipisah dari lib/api.ts karena sifatnya beda.
 *
 * lib/api.ts dipanggil dari Server Component, dan hasilnya di-cache 5 menit.
 * Yang di sini kebalikannya:
 *
 * - Berjalan di BROWSER. Sejak login wajib (cookie httpOnly), permintaan di
 *   sini TIDAK menembak backend langsung, semuanya lewat
 *   /api/teruskan/... (route handler Next.js yang membaca token dari cookie
 *   di server dan meneruskannya sebagai header Authorization). JavaScript di
 *   sini tidak pernah menyentuh token sama sekali.
 * - `cache: "no-store"` di semua permintaan. Panel admin adalah tempat orang
 *   memeriksa apakah perubahannya sudah masuk; menyajikan data lima menit lalu
 *   di layar ini membuatnya tampak seperti gagal menyimpan.
 * - Semua kegagalan diangkat sebagai GalatApi berisi pesan dari backend, bukan
 *   "Failed to fetch", pesan backend sudah berbahasa Indonesia dan menjelaskan
 *   sebabnya (mis. berita duplikat, matra tidak dikenal). GalatApi.status juga
 *   dipakai membedakan 401 (sesi habis) dari 403 (peran tidak cukup).
 */

import { keBeritaDariApi } from "./berita-map";
import type { Berita } from "./types";

const BASIS = "/api/teruskan";

export class GalatApi extends Error {
  constructor(
    pesan: string,
    /** Dipakai halaman admin: 401 = sesi habis, 403 = peran tidak cukup. */
    readonly status: number,
  ) {
    super(pesan);
    this.name = "GalatApi";
  }
}

async function minta<T>(
  jalur: string,
  opsi: { metode?: string; badan?: unknown } = {},
): Promise<T> {
  const { metode = "GET", badan } = opsi;

  let res: Response;
  try {
    res = await fetch(`${BASIS}${jalur}`, {
      method: metode,
      cache: "no-store",
      headers: {
        ...(badan !== undefined ? { "Content-Type": "application/json" } : {}),
      },
      body: badan !== undefined ? JSON.stringify(badan) : undefined,
    });
  } catch {
    // Jaringan putus / server Next.js sendiri bermasalah, bukan status
    // backend, tapi konsumen tetap hanya peduli "tidak bisa terhubung".
    throw new GalatApi("Tidak dapat menghubungi server. Coba muat ulang halaman.", 0);
  }

  if (res.status === 204) return undefined as T;

  const teks = await res.text();
  if (!res.ok) {
    let pesan = teks || `${res.status} ${res.statusText}`;
    try {
      const j = JSON.parse(teks);
      // FastAPI menaruh pesan di `detail`; untuk galat validasi Pydantic,
      // isinya array objek, dirangkai supaya tidak muncul "[object Object]".
      if (typeof j.detail === "string") pesan = j.detail;
      else if (Array.isArray(j.detail))
        pesan = j.detail
          .map((d: { loc?: string[]; msg?: string }) =>
            `${d.loc?.slice(1).join(".") ?? ""}: ${d.msg ?? ""}`.trim(),
          )
          .join("; ");
    } catch {
      /* bukan JSON, pakai teks apa adanya */
    }
    throw new GalatApi(pesan, res.status);
  }

  return teks ? (JSON.parse(teks) as T) : (undefined as T);
}

/* -------------------------------------------------------------- Berita --- */

export interface BeritaMasuk {
  judul: string;
  teks: string;
  nama_media: string;
  tier: string;
  url?: string | null;
  tanggal_terbit?: string | null;
  negara_kode: string;
  negara_terlibat: string[];
  /** SATU dari 6 nilai gabungan (3 matra + 3 kategori tambahan), bukan
   * `matra`, karena nilainya bisa berupa kategori tambahan yang BUKAN
   * matra. Backend memecahnya ke kolom matra/kategori_tambahan yang tepat
   * (models.py::pisah_klasifikasi_operasi). */
  klasifikasi_operasi: string;
  bentuk: string;
}

export interface StatusProses {
  id: number;
  status_ai: string;
  catatan_status: string | null;
  selesai: boolean;
  berita: unknown | null;
}

export function tambahBerita(data: BeritaMasuk): Promise<StatusProses> {
  return minta<StatusProses>("/admin/berita", { metode: "POST", badan: data });
}

export function statusProses(id: number | string): Promise<StatusProses> {
  return minta<StatusProses>(`/admin/berita/${id}/status`);
}

export interface SuntinganBerita {
  judul?: string;
  nama_media?: string;
  tier?: string;
  url?: string;
  tanggal_terbit?: string;
  negara_kode?: string;
  klasifikasi_operasi?: string;
  bentuk?: string;
}

export function suntingBerita(
  id: number | string,
  patch: SuntinganBerita,
): Promise<unknown> {
  return minta(`/admin/berita/${id}`, { metode: "PATCH", badan: patch });
}

export function hapusBerita(id: number | string): Promise<void> {
  return minta<void>(`/admin/berita/${id}`, { metode: "DELETE" });
}

export function prosesUlang(id: number | string): Promise<StatusProses> {
  return minta<StatusProses>(`/admin/berita/${id}/proses-ulang`, { metode: "POST" });
}

/* ------------------------------------------------------------- Antrean --- */

export interface AntreanItem {
  id: number;
  judul: string;
  status_ai: string;
  catatan_status: string | null;
  asal_input: string;
  nama_media: string | null;
  tanggal_crawl: string;
}

export interface Antrean {
  per_status: Record<string, number>;
  item: AntreanItem[];
}

export function ambilAntrean(): Promise<Antrean> {
  return minta<Antrean>("/admin/antrean");
}

/* --------------------------------------------------------- Daftar segar --- */

/**
 * Daftar berita tanpa cache, khusus panel admin.
 *
 * Dashboard publik memakai versi ber-cache di lib/api.ts. Di sini sengaja
 * memanggil ulang endpoint yang sama tanpa cache, bukan menumpang data yang
 * sudah ada di store: setelah admin menyimpan atau menyunting, yang harus
 * terlihat adalah keadaan database saat ini, bukan snapshot yang diambil
 * server saat halaman pertama dimuat.
 */
export async function ambilBeritaSegar(): Promise<Berita[]> {
  const data = await minta<unknown[]>("/berita?batas=300");
  return data.map(keBeritaDariApi);
}

/* --------------------------------------------------------------- Akun --- */

export interface AkunApi {
  id: number;
  username: string;
  role: string;
  aktif: boolean;
  dibuat_pada: string;
}

export function ambilAkun(): Promise<AkunApi[]> {
  return minta<AkunApi[]>("/akun");
}

export function buatAkun(data: {
  username: string;
  password: string;
  role: string;
}): Promise<AkunApi> {
  return minta<AkunApi>("/akun", { metode: "POST", badan: data });
}

export function ubahAkun(
  id: number,
  patch: { role?: string; aktif?: boolean; password?: string },
): Promise<AkunApi> {
  return minta<AkunApi>(`/akun/${id}`, { metode: "PATCH", badan: patch });
}
