/**
 * Gerbang cepat (langkah B, login wajib). Next.js 16 mengganti
 * `middleware.ts` menjadi `proxy.ts` (lihat
 * node_modules/next/dist/docs/.../middleware.md: konvensi lama sudah
 * deprecated), JANGAN membuat middleware.ts, tidak akan berjalan.
 *
 * PENTING: ini BUKAN batas keamanan, hanya penghemat perjalanan. Yang
 * dilakukan di sini cuma memeriksa APAKAH cookie sesi ada, bukan apakah
 * tokennya masih sah (itu perlu memanggil backend, dan proxy sengaja dibuat
 * ringan, dokumen proxy.js sendiri memperingatkan proxy bisa dijalankan
 * terpisah dari kode render, jadi tidak boleh bergantung pada modul/state
 * bersama). Batas keamanan SESUNGGUHNYA ada di backend
 * (app/auth.py::pengguna_saat_ini/butuh_peran) dan di app/api/teruskan/,
 * yang keduanya memeriksa token sungguhan tiap permintaan. Proxy ini hanya
 * mencegah perjalanan bolak-balik yang sudah pasti akan berakhir 401/redirect
 * di server, bukan menggantikan pemeriksaan itu.
 */

import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { KUNCI_COOKIE } from "@/lib/sesi-server";

export function proxy(request: NextRequest) {
  const adaSesi = request.cookies.has(KUNCI_COOKIE);
  if (!adaSesi) {
    const tujuan = new URL("/masuk", request.url);
    tujuan.searchParams.set("lanjut", request.nextUrl.pathname);
    return NextResponse.redirect(tujuan);
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    /*
     * Cocokkan semua path KECUALI:
     * - /masuk (halaman login sendiri, jangan sampai redirect loop)
     * - /api/sesi (route handler login/logout, harus bisa diakses tanpa sesi)
     * - /api/teruskan (route handler penerus: dipanggil lewat fetch() dari
     *   JS, bukan navigasi halaman. Kalau proxy me-redirect fetch ini ke
     *   /masuk, klien menerima HTML halaman login sebagai "balasan API" dan
     *   gagal parse JSON dengan pesan yang membingungkan. Route handler-nya
     *   sendiri SUDAH memeriksa cookie dan membalas 401 JSON yang bersih
     *   kalau tidak ada, jadi pengecualian di sini aman.)
     * - _next/static, _next/image, favicon.ico (aset Next.js)
     * - countries-110m.json (data peta statis di public/, dipakai PetaDunia)
     * - logo-aluta.png (logo di public/, harus tampil di halaman login
     *   sebelum ada sesi)
     */
    "/((?!masuk|api/sesi|api/teruskan|_next/static|_next/image|favicon.ico|countries-110m.json|logo-aluta.png).*)",
  ],
};
