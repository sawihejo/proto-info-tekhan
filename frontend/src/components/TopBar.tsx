"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useSesi } from "@/lib/sesi";
import type { Sesi } from "@/lib/types";
import ThemeToggle from "./ThemeToggle";

const NAV = [
  { href: "/", label: "Monitoring" },
  { href: "/peta-berita", label: "Peta Berita" },
  { href: "/tentang-data", label: "Tentang Data" },
];

const LABEL_PERAN: Record<Sesi["role"], string> = {
  pengguna: "Pengguna",
  pengelola: "Pengelola",
  admin: "Admin",
};

export default function TopBar({
  crawlTerakhir,
}: {
  crawlTerakhir: string | null;
}) {
  const path = usePathname();
  const { sesi, logout } = useSesi();

  // Halaman login sengaja tanpa bar: menampilkan nav/tombol admin/status
  // sesi di atas form "Masuk" sebelum ada sesi sama sekali tidak berguna,
  // dan sempat membingungkan (bar dashboard tetap terlihat penuh padahal
  // pengguna belum/sedang login).
  if (path === "/masuk") return null;

  return (
    <header className="neu mb-4 flex flex-wrap items-center gap-3 px-4 py-3 sm:mb-6 sm:gap-4 sm:px-5 sm:py-4">
      <Link href="/" className="flex min-w-0 items-center gap-2.5 sm:gap-3">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/logo-aluta.png"
          alt="ALUTA"
          width={44}
          height={44}
          className="h-10 w-10 shrink-0 sm:h-11 sm:w-11"
        />
        <div className="min-w-0">
          {/* text-base: h1 identitas produk ini harus tetap paling menonjol
              di halaman, tapi sebelumnya (13px→14px) justru lebih kecil
              daripada SectionTitle 15px yang dipakai tiap judul kartu di
              bawahnya, hierarki terbalik. */}
          <h1 className="truncate text-base leading-tight font-semibold tracking-tight">
            Dashboard Berita Teknologi Pertahanan
          </h1>
          <p className="hidden text-[15px] text-[var(--ink-soft)] sm:block">
            Prototipe OSINT · Indonesia &amp; 10 negara mitra kerja sama militer
          </p>
        </div>
      </Link>

      <nav className="ml-auto flex flex-wrap items-center gap-2">
        {NAV.map((n) => (
          <Link
            key={n.href}
            href={n.href}
            data-active={path === n.href ? "true" : "false"}
            className="neu-flat neu-press rounded-full px-3 py-2 text-xs font-medium text-[var(--ink-soft)] sm:px-4"
          >
            {n.label}
          </Link>
        ))}

        <ThemeToggle />

        {/* Panel Admin: peran pengelola dan admin. Kelola Akun: admin saja.
            Backend menolak keduanya di lapisan API juga (butuh_peran),
            ini murni supaya link yang pasti akan ditolak tidak ditampilkan. */}
        {sesi && (sesi.role === "pengelola" || sesi.role === "admin") && (
          <Link
            href="/admin"
            data-active={
              path.startsWith("/admin") && path !== "/admin/akun" ? "true" : "false"
            }
            className="neu-flat neu-press rounded-full px-3 py-2 text-xs font-semibold text-[var(--accent-text)] sm:px-4"
          >
            Panel Admin
          </Link>
        )}
        {sesi && sesi.role === "admin" && (
          <Link
            href="/admin/akun"
            data-active={path === "/admin/akun" ? "true" : "false"}
            className="neu-flat neu-press rounded-full px-3 py-2 text-xs font-semibold text-[var(--accent-text)] sm:px-4"
          >
            Kelola Akun
          </Link>
        )}

        {sesi && (
          <button
            type="button"
            onClick={() => void logout()}
            className="neu-flat neu-press cursor-pointer rounded-full px-3 py-2 text-xs font-medium text-[var(--ink-soft)] sm:px-4"
          >
            Keluar ({sesi.username}, {LABEL_PERAN[sesi.role]})
          </button>
        )}
      </nav>

      <div className="neu-in hidden px-3.5 py-2 xl:block">
        <p className="label-xs">Crawl terakhir</p>
        <p className="text-[15px] font-medium tabular-nums">
          {crawlTerakhir
            ? new Date(crawlTerakhir).toLocaleString("id-ID")
            : "belum ada"}
        </p>
      </div>
    </header>
  );
}
