/**
 * Akses sesi dari sisi server (Server Component, Route Handler).
 *
 * Token disimpan sebagai cookie httpOnly (langkah B, login wajib): JavaScript
 * di browser TIDAK BISA membacanya (lihat app/api/sesi/route.ts untuk alasan
 * kenapa cookie ini di-set di origin Next.js, bukan langsung dari FastAPI).
 * Berkas ini satu-satunya tempat cookie itu dibaca.
 */

import { cookies } from "next/headers";
import type { NextResponse } from "next/server";
import type { Peran } from "./types";

export const KUNCI_COOKIE = "sesi_dashboard";

const BASIS_BACKEND =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export async function ambilTokenServer(): Promise<string | null> {
  const toko = await cookies();
  return toko.get(KUNCI_COOKIE)?.value ?? null;
}

/**
 * Peran yang cookie sesinya BOLEH persisten (bertahan lewat tutup-buka
 * browser). Selebihnya (pengelola, admin) dapat cookie SESI: hilang saat
 * browser ditutup, sejalan dengan batas waktu lebih ketat untuk peran
 * berhak tulis (brief keamanan sesi, 29 September 2026, backend/app/auth.py
 * IDLE_TIMEOUT_JAM/BATAS_ABSOLUT_JAM). Ini lapisan TAMBAHAN, bukan pengaman
 * utama, beberapa browser bisa memulihkan cookie sesi lewat fitur
 * "lanjutkan tab", jadi idle/batas absolut di token sendiri tetap yang
 * benar-benar menegakkan batas waktu.
 */
const PERAN_COOKIE_PERSISTEN: Peran[] = ["pengguna"];

/**
 * Pasang cookie sesi dari hasil TokenOut backend (login ATAU perpanjangan
 * lewat /api/auth/saya). Satu titik tunggal dipakai app/api/sesi/route.ts
 * (login) dan app/api/sesi/perpanjang/route.ts (perpanjangan navigasi),
 * supaya aturan persisten-vs-sesi dan perhitungan maxAge tidak terduplikasi
 * di dua tempat dan diam-diam menyimpang.
 */
export function pasangCookieSesi(
  jawaban: NextResponse,
  data: { token: string; kedaluwarsa: string; role: Peran },
): void {
  const maxAgeDetik = Math.max(
    0,
    Math.floor((new Date(data.kedaluwarsa).getTime() - Date.now()) / 1000),
  );
  jawaban.cookies.set(KUNCI_COOKIE, data.token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    // maxAge HANYA dipasang untuk peran yang boleh persisten, untuk
    // lainnya cookie ini jadi cookie sesi (tanpa maxAge/expires) yang
    // dihapus browser saat ditutup.
    ...(PERAN_COOKIE_PERSISTEN.includes(data.role) ? { maxAge: maxAgeDetik } : {}),
  });
}

export interface SesiRingkas {
  username: string;
  role: Peran;
}

/**
 * Hasil pemeriksaan sesi, dengan TIGA kemungkinan yang sengaja dibedakan
 * (bukan cuma sesi | null):
 *
 * - "ok": token sah, sesi didapat.
 * - "tidak-masuk": tidak ada cookie, atau backend membalas 401 (token
 *   memang tidak/tidak lagi sah). Pemanggil boleh mengarahkan ke /masuk.
 * - "backend-mati": backend tidak bisa dihubungi sama sekali. HARUS
 *   diperlakukan beda dari "tidak-masuk": mengarahkan pengguna yang
 *   sebenarnya sudah login ke halaman masuk hanya karena backend sedang
 *   di-restart adalah pelajaran lama yang sengaja dipindahkan ke sini
 *   dari lib/sesi.tsx versi localStorage (baca komentar di git blame
 *   sebelum perombakan login wajib), backend mati harus menghasilkan
 *   baner galat, bukan menendang pengguna keluar dari sesinya.
 */
export type HasilSesi =
  | { status: "ok"; sesi: SesiRingkas }
  | { status: "tidak-masuk" }
  | { status: "backend-mati" };

export async function periksaSesiServer(): Promise<HasilSesi> {
  const token = await ambilTokenServer();
  if (!token) return { status: "tidak-masuk" };

  let res: Response;
  try {
    res = await fetch(`${BASIS_BACKEND}/api/auth/saya`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
  } catch {
    return { status: "backend-mati" };
  }

  if (res.status === 401) return { status: "tidak-masuk" };
  if (!res.ok) return { status: "backend-mati" };

  const data = (await res.json()) as { username: string; role: Peran };
  return { status: "ok", sesi: { username: data.username, role: data.role } };
}

/**
 * Versi ringkas untuk pemanggil yang hanya butuh tahu "siapa yang login,
 * kalau ada" tanpa peduli membedakan sebabnya (root layout, untuk tampilan
 * TopBar), root layout sendiri TIDAK melakukan redirect apa pun berdasarkan
 * ini, jadi menyamakan "tidak-masuk" dan "backend-mati" jadi null di sini
 * aman: keduanya sama-sama berarti "tampilkan TopBar seolah belum masuk",
 * dan baner galat backend mati sudah datang dari ambilAman(ambilMeta())
 * di layout.tsx, bukan dari fungsi ini.
 */
export async function ambilSesiServer(): Promise<SesiRingkas | null> {
  const hasil = await periksaSesiServer();
  return hasil.status === "ok" ? hasil.sesi : null;
}
