/**
 * Login/logout (langkah B, login wajib). Route Handler, bukan Server
 * Component, karena cookies().set()/.delete() hanya bisa dipanggil di sini
 * atau di Server Function (next/headers cookies.md: "Setting cookies is
 * not supported during Server Component rendering").
 *
 * Kenapa cookie di-set pada origin Next.js (di sini), bukan langsung dari
 * FastAPI: cookie lintas-origin (browser ke localhost:8000) butuh
 * SameSite=None + HTTPS, syarat yang tidak dipenuhi lingkungan pengembangan
 * lokal (http://localhost), inilah keberatan yang didokumentasikan di
 * backend/app/schemas.py (TokenOut). Dengan cookie di-set di origin Next
 * (localhost:3000), cookie itu SAME-ORIGIN untuk browser, dan permintaan ke
 * FastAPI (localhost:8000) dilakukan server-ke-server dari route handler
 * ini, membawa token sebagai header Authorization biasa. Keberatan lama itu
 * terjawab, bukan diabaikan.
 */

import { NextResponse } from "next/server";
import { ambilTokenServer, KUNCI_COOKIE, pasangCookieSesi } from "@/lib/sesi-server";
import type { Peran } from "@/lib/types";

const BASIS_BACKEND =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  if (!body || typeof body.username !== "string" || typeof body.password !== "string") {
    return NextResponse.json({ detail: "Username dan password wajib diisi." }, { status: 422 });
  }

  let res: Response;
  try {
    res = await fetch(`${BASIS_BACKEND}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: body.username, password: body.password }),
      cache: "no-store",
    });
  } catch {
    return NextResponse.json(
      { detail: `Tidak dapat menghubungi backend di ${BASIS_BACKEND}. Pastikan API sedang berjalan.` },
      { status: 502 },
    );
  }

  const teks = await res.text();
  if (!res.ok) {
    // Teruskan status dan pesan backend apa adanya (mis. 401 "Username atau
    // password salah"), supaya halaman /masuk menampilkan pesan yang sama
    // persis dengan yang FastAPI kirim, bukan pesan generik di sini.
    return new NextResponse(teks, {
      status: res.status,
      headers: { "Content-Type": "application/json" },
    });
  }

  const data = JSON.parse(teks) as {
    token: string;
    kedaluwarsa: string;
    username: string;
    role: Peran;
  };

  const jawaban = NextResponse.json({ username: data.username, role: data.role });
  pasangCookieSesi(jawaban, data);
  return jawaban;
}

export async function DELETE() {
  // Cabut token di server (users.versi_token, backend/app/auth.py),
  // BUKAN cuma menghapus cookie di browser ini. Tanpa ini, token yang
  // sudah terbit tetap sah sampai `exp`-nya walau pemakai sudah menekan
  // "Keluar" (mis. kalau token itu sempat disalin/dicuri sebelum logout).
  const token = await ambilTokenServer();
  if (token) {
    try {
      await fetch(`${BASIS_BACKEND}/api/auth/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        cache: "no-store",
      });
    } catch {
      /* Backend tidak terjangkau, cookie di browser ini tetap dihapus di
         bawah. Token lama jadi tidak tercabut di server, tapi tidak ada
         yang bisa dilakukan client selain itu; risikonya dibatasi idle
         timeout peran (backend/app/auth.py::IDLE_TIMEOUT_JAM). */
    }
  }

  const jawaban = NextResponse.json({ ok: true });
  jawaban.cookies.delete(KUNCI_COOKIE);
  return jawaban;
}
