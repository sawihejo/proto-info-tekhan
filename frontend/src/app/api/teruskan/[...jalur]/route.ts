/**
 * Penerus terautentikasi ke FastAPI, dipakai lib/api-admin.ts (panel admin,
 * berjalan di browser).
 *
 * Karena token disimpan sebagai cookie httpOnly, JavaScript di browser tidak
 * bisa lagi membacanya untuk dipasang sebagai header Authorization sendiri
 * (pola lama di api-admin.ts, sebelum login wajib). Route handler ini
 * mengambil alih: baca token dari cookie DI SERVER, teruskan permintaan ke
 * backend dengan header Authorization yang benar, lalu teruskan balasannya
 * (status code dan body) apa adanya ke klien.
 *
 * Header Authorization dari KLIEN sengaja TIDAK PERNAH diteruskan, hanya
 * yang berasal dari cookie di server ini. Kalau tidak, endpoint ini jadi
 * proxy Authorization terbuka yang menembus kontrol cookie httpOnly-nya
 * sendiri.
 */

import { NextResponse, type NextRequest } from "next/server";
import { ambilTokenServer } from "@/lib/sesi-server";

const BASIS_BACKEND =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

async function teruskan(
  req: NextRequest,
  { params }: { params: Promise<{ jalur: string[] }> },
) {
  const { jalur } = await params;
  const token = await ambilTokenServer();
  if (!token) {
    return NextResponse.json(
      { detail: "Sesi tidak sah atau sudah berakhir. Silakan masuk kembali." },
      { status: 401 },
    );
  }

  const url = `${BASIS_BACKEND}/api/${jalur.join("/")}${req.nextUrl.search}`;
  const badan =
    req.method !== "GET" && req.method !== "HEAD" ? await req.text() : undefined;

  let res: Response;
  try {
    res = await fetch(url, {
      method: req.method,
      headers: {
        ...(badan !== undefined ? { "Content-Type": "application/json" } : {}),
        Authorization: `Bearer ${token}`,
      },
      body: badan,
      cache: "no-store",
    });
  } catch {
    return NextResponse.json(
      { detail: `Tidak dapat menghubungi backend di ${BASIS_BACKEND}. Pastikan API sedang berjalan.` },
      { status: 502 },
    );
  }

  if (res.status === 204) return new NextResponse(null, { status: 204 });

  const teks = await res.text();
  return new NextResponse(teks, {
    status: res.status,
    headers: { "Content-Type": res.headers.get("Content-Type") ?? "application/json" },
  });
}

export const GET = teruskan;
export const POST = teruskan;
export const PATCH = teruskan;
export const DELETE = teruskan;
