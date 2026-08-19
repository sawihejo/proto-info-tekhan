"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { useToko } from "@/lib/store";
import ThemeToggle from "./ThemeToggle";

const NAV = [
  { href: "/", label: "Dashboard" },
  { href: "/tentang-data", label: "Tentang Data" },
];

export default function TopBar() {
  const path = usePathname();
  const router = useRouter();
  const { sesi, logout, siap, meta } = useToko();

  return (
    <header className="neu mb-4 flex flex-wrap items-center gap-3 px-4 py-3 sm:mb-6 sm:gap-4 sm:px-5 sm:py-4">
      <Link href="/" className="flex min-w-0 items-center gap-2.5 sm:gap-3">
        <div className="neu-in flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl text-sm font-bold text-[var(--accent)] sm:h-10 sm:w-10">
          DT
        </div>
        <div className="min-w-0">
          <h1 className="truncate text-[13px] leading-tight font-semibold tracking-tight sm:text-sm">
            Dashboard Berita Teknologi Pertahanan
          </h1>
          <p className="hidden text-[11px] text-[var(--ink-soft)] sm:block">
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

        {siap && sesi ? (
          <>
            <Link
              href="/admin"
              data-active={path.startsWith("/admin") ? "true" : "false"}
              className="neu-flat neu-press rounded-full px-3 py-2 text-xs font-semibold text-[var(--accent)] sm:px-4"
            >
              Panel Admin
            </Link>
            <button
              type="button"
              onClick={() => {
                logout();
                router.push("/");
              }}
              className="neu-flat neu-press cursor-pointer rounded-full px-3 py-2 text-xs font-medium text-[var(--ink-soft)] sm:px-4"
            >
              Keluar ({sesi.username})
            </button>
          </>
        ) : (
          <Link
            href="/admin/login"
            data-active={path.startsWith("/admin") ? "true" : "false"}
            className="neu-flat neu-press rounded-full px-3 py-2 text-xs font-medium text-[var(--ink-soft)] sm:px-4"
          >
            Masuk Admin
          </Link>
        )}
      </nav>

      <div className="neu-in hidden px-3.5 py-2 xl:block">
        <p className="label-xs">Crawl terakhir</p>
        <p className="text-[11px] font-medium tabular-nums">
          {meta?.crawl_terakhir
            ? new Date(meta.crawl_terakhir).toLocaleString("id-ID")
            : "—"}
        </p>
      </div>
    </header>
  );
}
