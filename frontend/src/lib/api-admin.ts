/**
 * Klien API untuk panel admin — dipisah dari lib/api.ts karena sifatnya beda.
 *
 * lib/api.ts dipanggil dari Server Component, tanpa kredensial, dan hasilnya
 * di-cache 5 menit. Yang di sini kebalikannya:
 *
 * - Berjalan di BROWSER, karena butuh token yang tersimpan di localStorage.
 *   Server Component tidak punya akses ke sana.
 * - `cache: "no-store"` di semua permintaan. Panel admin adalah tempat orang
 *   memeriksa apakah perubahannya sudah masuk; menyajikan data lima menit lalu
 *   di layar ini membuatnya tampak seperti gagal menyimpan.
 * - Semua kegagalan diangkat sebagai GalatApi berisi pesan dari backend, bukan
 *   "Failed to fetch" — pesan backend sudah berbahasa Indonesia dan menjelaskan
 *   sebabnya (mis. berita duplikat, matra tidak dikenal).
 */

import type { Berita } from "./types";

const BASIS =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export class GalatApi extends Error {
  constructor(
    pesan: string,
    /** Dipakai halaman admin untuk membedakan sesi kedaluwarsa (401). */
    readonly status: number,
  ) {
    super(pesan);
    this.name = "GalatApi";
  }
}

async function minta<T>(
  jalur: string,
  opsi: { metode?: string; token?: string | null; badan?: unknown } = {},
): Promise<T> {
  const { metode = "GET", token, badan } = opsi;

  let res: Response;
  try {
    res = await fetch(`${BASIS}${jalur}`, {
      method: metode,
      cache: "no-store",
      headers: {
        ...(badan !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: badan !== undefined ? JSON.stringify(badan) : undefined,
    });
  } catch {
    // Jaringan putus / backend mati: fetch melempar TypeError tanpa status.
    throw new GalatApi(
      `Tidak dapat menghubungi backend di ${BASIS}. Pastikan API sedang berjalan.`,
      0,
    );
  }

  if (res.status === 204) return undefined as T;

  const teks = await res.text();
  if (!res.ok) {
    let pesan = teks || `${res.status} ${res.statusText}`;
    try {
      const j = JSON.parse(teks);
      // FastAPI menaruh pesan di `detail`; untuk galat validasi Pydantic,
      // isinya array objek — dirangkai supaya tidak muncul "[object Object]".
      if (typeof j.detail === "string") pesan = j.detail;
      else if (Array.isArray(j.detail))
        pesan = j.detail
          .map((d: { loc?: string[]; msg?: string }) =>
            `${d.loc?.slice(1).join(".") ?? ""}: ${d.msg ?? ""}`.trim(),
          )
          .join("; ");
    } catch {
      /* bukan JSON — pakai teks apa adanya */
    }
    throw new GalatApi(pesan, res.status);
  }

  return teks ? (JSON.parse(teks) as T) : (undefined as T);
}

/* ---------------------------------------------------------------- Sesi --- */

export interface SesiApi {
  token: string;
  kedaluwarsa: string;
  username: string;
  role: string;
}

export function login(username: string, password: string): Promise<SesiApi> {
  return minta<SesiApi>("/api/auth/login", {
    metode: "POST",
    badan: { username, password },
  });
}

/** Pastikan token yang tersimpan masih berlaku; melempar 401 kalau tidak. */
export function periksaSesi(token: string): Promise<SesiApi> {
  return minta<SesiApi>("/api/auth/saya", { token });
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
  matra: string;
  bentuk: string;
}

export interface StatusProses {
  id: number;
  status_ai: string;
  catatan_status: string | null;
  selesai: boolean;
  berita: unknown | null;
}

export function tambahBerita(
  token: string,
  data: BeritaMasuk,
): Promise<StatusProses> {
  return minta<StatusProses>("/api/admin/berita", {
    metode: "POST",
    token,
    badan: data,
  });
}

export function statusProses(
  token: string,
  id: number | string,
): Promise<StatusProses> {
  return minta<StatusProses>(`/api/admin/berita/${id}/status`, { token });
}

export interface SuntinganBerita {
  judul?: string;
  nama_media?: string;
  tier?: string;
  url?: string;
  tanggal_terbit?: string;
  negara_kode?: string;
  matra?: string;
  bentuk?: string;
}

export function suntingBerita(
  token: string,
  id: number | string,
  patch: SuntinganBerita,
): Promise<unknown> {
  return minta(`/api/admin/berita/${id}`, {
    metode: "PATCH",
    token,
    badan: patch,
  });
}

export function hapusBerita(token: string, id: number | string): Promise<void> {
  return minta<void>(`/api/admin/berita/${id}`, { metode: "DELETE", token });
}

export function prosesUlang(
  token: string,
  id: number | string,
): Promise<StatusProses> {
  return minta<StatusProses>(`/api/admin/berita/${id}/proses-ulang`, {
    metode: "POST",
    token,
  });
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

export function ambilAntrean(token: string): Promise<Antrean> {
  return minta<Antrean>("/api/admin/antrean", { token });
}

/* --------------------------------------------------------- Daftar segar --- */

/**
 * Daftar berita tanpa cache, khusus panel admin.
 *
 * Dashboard publik memakai versi ber-cache di lib/api.ts. Di sini sengaja
 * memanggil ulang endpoint yang sama tanpa cache, bukan menumpang data yang
 * sudah ada di store: setelah admin menyimpan atau menyunting, yang harus
 * terlihat adalah keadaan database saat ini — bukan snapshot yang diambil
 * server saat halaman pertama dimuat.
 */
export async function ambilBeritaSegar(): Promise<Berita[]> {
  const { keBeritaDariApi } = await import("./api");
  const data = await minta<unknown[]>("/api/berita?batas=300");
  return data.map(keBeritaDariApi);
}
