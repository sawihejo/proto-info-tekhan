"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { META_DATA } from "@/lib/mock-data";
import { useToko } from "@/lib/store";

const NAV = [
  { href: "/", label: "Dashboard" },
  { href: "/tentang-data", label: "Tentang Data" },
];

export default function TopBar() {
  const path = usePathname();
  const router = useRouter();
  const { sesi, logout, siap } = useToko();

  return (
    <header className="neu mb-6 flex flex-wrap items-center gap-4 px-5 py-4">
      <Link href="/" className="flex items-center gap-3">
        <div className="neu-in flex h-10 w-10 items-center justify-center rounded-2xl text-sm font-bold text-[var(--accent)]">
          DT
        </div>
        <div>
          <h1 className="text-sm leading-tight font-semibold tracking-tight">
            Dashboard Berita Teknologi Pertahanan
          </h1>
          <p className="text-[11px] text-[var(--ink-soft)]">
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
            className="neu-flat neu-press rounded-full px-4 py-2 text-xs font-medium text-[var(--ink-soft)]"
          >
            {n.label}
          </Link>
        ))}

        {siap && sesi ? (
          <>
            <Link
              href="/admin"
              data-active={path.startsWith("/admin") ? "true" : "false"}
              className="neu-flat neu-press rounded-full px-4 py-2 text-xs font-semibold text-[var(--accent)]"
            >
              Panel Admin
            </Link>
            <button
              type="button"
              onClick={() => {
                logout();
                router.push("/");
              }}
              className="neu-flat neu-press cursor-pointer rounded-full px-4 py-2 text-xs font-medium text-[var(--ink-soft)]"
            >
              Keluar ({sesi.username})
            </button>
          </>
        ) : (
          <Link
            href="/admin/login"
            data-active={path.startsWith("/admin") ? "true" : "false"}
            className="neu-flat neu-press rounded-full px-4 py-2 text-xs font-medium text-[var(--ink-soft)]"
          >
            Masuk Admin
          </Link>
        )}
      </nav>

      <div className="neu-in hidden px-3.5 py-2 xl:block">
        <p className="label-xs">Crawl terakhir</p>
        <p className="text-[11px] font-medium tabular-nums">
          {new Date(META_DATA.crawl_terakhir).toLocaleString("id-ID")}
        </p>
      </div>
    </header>
  );
}
