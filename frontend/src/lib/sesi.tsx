"use client";

import { useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  type ReactNode,
} from "react";
import type { Sesi } from "./types";

// Jeda antar panggilan perpanjangan sesi (brief keamanan sesi, 29 September
// 2026). Lebih pendek dari idle timeout PALING KETAT (admin, 30 menit,
// backend/app/auth.py::IDLE_TIMEOUT_JAM) supaya tab yang tetap terbuka dan
// dipakai aktif tidak sampai ter-idle-timeout hanya karena jarang navigasi
// antar halaman (SPA: pindah tab dalam satu halaman tidak memicu request
// baru ke Server Component).
const JEDA_PERPANJANG_MS = 5 * 60 * 1000;

interface TokoSesi {
  sesi: Sesi | null;
  /** Panggil DELETE /api/sesi (hapus cookie) lalu arahkan ke /masuk. */
  logout: () => Promise<void>;
}

const Ctx = createContext<TokoSesi | null>(null);

/**
 * Sesi login (langkah B, login wajib). Berbeda TOTAL dari versi sebelum
 * login wajib: dulu context ini membaca localStorage lewat useEffect saat
 * mount lalu memverifikasi ulang ke backend (lihat git blame kalau perlu
 * melihat versi lama), sekarang backend SUDAH diverifikasi di server
 * (root layout, lewat lib/sesi-server.ts) sebelum halaman dikirim ke
 * browser, jadi tidak ada lagi "jendela belum tahu" yang butuh state
 * `siap` maupun efek async saat mount. `sesiAwal` diterima sebagai prop
 * dari Server Component pemanggil (app/layout.tsx), bukan dibaca ulang di
 * sini.
 *
 * Token TIDAK ada di context ini sama sekali: tersimpan sebagai cookie
 * httpOnly yang tidak bisa dibaca JavaScript. Pemanggilan API dari client
 * (lib/api-admin.ts) lewat /api/teruskan/... yang membaca cookie di server.
 */
export function PenyediaSesi({
  sesiAwal,
  children,
}: {
  sesiAwal: Sesi | null;
  children: ReactNode;
}) {
  const router = useRouter();

  const logout = useCallback(async () => {
    try {
      await fetch("/api/sesi", { method: "DELETE" });
    } catch {
      /* cookie di server tetap terhapus oleh percobaan berikutnya kalau ini
         gagal karena jaringan; tidak ada yang bisa dilakukan client di sini
         selain tetap melanjutkan ke /masuk. */
    }
    router.replace("/masuk");
    // router.refresh() memaksa Server Component (root layout, dst) membaca
    // ulang cookie yang baru saja dihapus, tanpa ini `sesi` yang sudah
    // di-render di TopBar tetap terlihat "login" sampai navigasi berikutnya.
    router.refresh();
  }, [router]);

  const nilai = useMemo(() => ({ sesi: sesiAwal, logout }), [sesiAwal, logout]);

  // Perpanjangan idle timeout (brief keamanan sesi, 29 September 2026).
  // periksaSesiServer() (root layout, Server Component) SUDAH menerima
  // token baru dari backend tiap navigasi, tapi Server Component tidak
  // boleh menulis cookie, jadi di sinilah token itu benar-benar disimpan
  // ulang, lewat route handler yang boleh menulis cookie (lib/sesi-server.ts
  // ::pasangCookieSesi, dipanggil dari app/api/sesi/perpanjang/route.ts).
  //
  // Dipanggil sekali saat mount (setara satu navigasi/muat halaman) lalu
  // diulang tiap JEDA_PERPANJANG_MS selama tab tetap terbuka, bukan
  // menunggu event "aktivitas" yang lebih presisi (gerak mouse, dsb): tab
  // yang terbuka tanpa navigasi selama itu dianggap masih dipakai,
  // konsisten dengan cara idle timeout dihitung di backend (umur satu
  // token, bukan aktivitas per detik).
  useEffect(() => {
    if (!sesiAwal) return;

    let dibatalkan = false;
    const perpanjang = () => {
      fetch("/api/sesi/perpanjang", { method: "POST" }).catch(() => {
        /* jaringan/backend bermasalah sesaat, percobaan berikutnya
           (JEDA_PERPANJANG_MS lagi) akan mencoba ulang; tidak perlu
           menampilkan apa pun ke pemakai untuk kegagalan sesaat begini. */
      });
    };

    perpanjang();
    const id = setInterval(() => {
      if (!dibatalkan) perpanjang();
    }, JEDA_PERPANJANG_MS);

    return () => {
      dibatalkan = true;
      clearInterval(id);
    };
    // Sengaja hanya bergantung pada IDENTITAS pemakai (ganti akun = mulai
    // ulang timer), bukan seluruh objek sesiAwal yang berubah tiap navigasi.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sesiAwal?.username]);

  return <Ctx.Provider value={nilai}>{children}</Ctx.Provider>;
}

export function useSesi() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useSesi harus dipakai di dalam <PenyediaSesi>");
  return c;
}
