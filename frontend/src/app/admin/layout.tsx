import { redirect } from "next/navigation";
import type { ReactNode } from "react";
import { periksaSesiServer } from "@/lib/sesi-server";

/**
 * Penjaga peran sisi server untuk seluruh /admin/* (langkah B, login
 * wajib). Menggantikan pola lama di admin/page.tsx (useEffect redirect +
 * blok "Memeriksa sesi…" yang tampil sebentar sebelum redirect), sekarang
 * pemeriksaan terjadi SEBELUM halaman dikirim ke browser, jadi tidak ada
 * lagi kedipan blok "Memeriksa sesi…".
 *
 * proxy.ts (gerbang cepat) hanya memeriksa cookie ADA atau tidak; di sinilah
 * tokennya benar-benar diverifikasi ke backend dan perannya diperiksa.
 *
 * "backend-mati" SENGAJA tidak dianggap sama dengan "tidak-masuk": kalau
 * backend sedang restart, pengguna yang sebenarnya sudah login tidak boleh
 * dilempar ke /masuk (itu pelajaran lama yang dipindahkan dari sesi.tsx
 * versi localStorage), di sini cukup tampilkan pesan, biarkan pengguna
 * memuat ulang sendiri setelah backend hidup lagi.
 */
export default async function AdminLayout({ children }: { children: ReactNode }) {
  const hasil = await periksaSesiServer();

  if (hasil.status === "tidak-masuk") {
    redirect("/masuk");
  }

  if (hasil.status === "backend-mati") {
    return (
      <main className="neu p-8 text-sm text-[var(--ink-soft)]">
        Tidak dapat menghubungi backend. Pastikan API sedang berjalan, lalu
        muat ulang halaman ini.
      </main>
    );
  }

  // Peran "pengguna" (baca saja) tidak berhak masuk panel admin sama sekali.
  if (hasil.sesi.role === "pengguna") {
    redirect("/");
  }

  return children;
}
