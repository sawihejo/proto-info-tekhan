/**
 * Perpanjangan sesi (brief keamanan sesi, 29 September 2026).
 *
 * KENAPA ROUTE HANDLER TERPISAH, BUKAN DI ROOT LAYOUT
 * lib/sesi-server.ts::periksaSesiServer() (dipanggil dari root layout, sebuah
 * Server Component) SUDAH memanggil GET /api/auth/saya tiap navigasi dan
 * SUDAH menerima token baru dengan idle timeout diperpanjang, tapi Server
 * Component tidak boleh memanggil cookies().set() ("Setting cookies is not
 * supported during Server Component rendering", next/headers cookies.md).
 * Token baru itu, sebelum route ini ada, dibuang begitu saja: idle timeout
 * di backend jadi tidak pernah benar-benar diperpanjang, walau pemakainya
 * terus aktif (lihat catatan lama di lib/sesi-server.ts sebelum perombakan
 * ini).
 *
 * Route Handler INI yang mengambil alih penyimpanannya: dipanggil dari
 * Client Component (lib/sesi.tsx::PenyediaSesi) lewat fetch(), bukan dari
 * render Server Component, jadi cookies().set() sah dipanggil di sini.
 */

import { NextResponse } from "next/server";
import { ambilTokenServer, KUNCI_COOKIE, pasangCookieSesi } from "@/lib/sesi-server";
import type { Peran } from "@/lib/types";

const BASIS_BACKEND =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export async function POST() {
  const token = await ambilTokenServer();
  if (!token) {
    return NextResponse.json({ diperpanjang: false }, { status: 401 });
  }

  let res: Response;
  try {
    res = await fetch(`${BASIS_BACKEND}/api/auth/saya`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
  } catch {
    // Backend tidak terjangkau, bukan berarti sesinya tidak sah, jadi
    // cookie TIDAK dihapus di sini. Sama seperti periksaSesiServer(),
    // "backend mati" harus dibedakan dari "sesi habis".
    return NextResponse.json({ diperpanjang: false }, { status: 502 });
  }

  if (res.status === 401) {
    // Token memang sudah tidak sah (lewat batas absolut, dicabut lewat
    // versi_token, atau akun dinonaktifkan), hapus cookie di sini supaya
    // navigasi berikutnya konsisten dengan proxy.ts/root layout.
    const jawaban = NextResponse.json({ diperpanjang: false }, { status: 401 });
    jawaban.cookies.delete(KUNCI_COOKIE);
    return jawaban;
  }
  if (!res.ok) {
    return NextResponse.json({ diperpanjang: false }, { status: res.status });
  }

  const data = (await res.json()) as {
    token: string;
    kedaluwarsa: string;
    username: string;
    role: Peran;
  };

  const jawaban = NextResponse.json({ diperpanjang: true });
  pasangCookieSesi(jawaban, data);
  return jawaban;
}
