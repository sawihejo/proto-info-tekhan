"use client";

import type { ReactNode } from "react";

export function Card({
  children,
  className = "",
  padded = true,
}: {
  children: ReactNode;
  className?: string;
  padded?: boolean;
}) {
  return (
    <div className={`neu ${padded ? "p-4 sm:p-5" : ""} ${className}`}>
      {children}
    </div>
  );
}

export function SectionTitle({
  title,
  hint,
  right,
  sebagai = "h2",
}: {
  title: string;
  hint?: string;
  right?: ReactNode;
  /** Default h2 (judul kartu). h3 dipakai untuk sub-judul DI DALAM satu
   * kartu (mis. "Tren dan Peringkat" di bawah "Monitoring Mingguan" setelah
   * kedua kartu digabung, langkah 5 perombakan 1 September 2026) supaya
   * tetap satu h2 per kartu, bukan dua judul setingkat dalam elemen yang
   * sama. Ukurannya sengaja disamakan text-[19px] di kedua kasus, yang
   * berbeda cuma tingkat heading semantiknya, bukan tampilannya. */
  sebagai?: "h2" | "h3";
}) {
  const Judul = sebagai;
  return (
    <div className="mb-4 flex items-end justify-between gap-4">
      <div>
        <Judul className="text-[19px] font-semibold tracking-tight">
          {title}
        </Judul>
        {hint && (
          <p className="mt-0.5 text-xs text-[var(--ink-soft)]">{hint}</p>
        )}
      </div>
      {right}
    </div>
  );
}

export function Pill({
  children,
  active,
  onClick,
  title,
}: {
  children: ReactNode;
  active?: boolean;
  onClick?: () => void;
  title?: string;
}) {
  return (
    <button
      type="button"
      title={title}
      onClick={onClick}
      data-active={active ? "true" : "false"}
      className="neu-flat neu-press cursor-pointer rounded-full px-3.5 py-1.5 text-xs font-medium text-[var(--ink-soft)] data-[active=true]:font-semibold"
    >
      {children}
    </button>
  );
}

export function Tag({ children }: { children: ReactNode }) {
  return (
    <span className="neu-in rounded-full px-2.5 py-1 text-[15px] font-medium text-[var(--ink-soft)]">
      {children}
    </span>
  );
}

/** Penanda asal input berita, transparansi crawler vs input admin. */
export function BadgeAsal({ asal }: { asal: "crawler" | "admin_input" }) {
  const admin = asal === "admin_input";
  return (
    <span
      title={
        admin
          ? "Ditambahkan manual oleh admin, lalu diproses pipeline AI yang sama"
          : "Dikumpulkan otomatis oleh crawler"
      }
      className="neu-in inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[15px] font-semibold"
      style={{ color: admin ? "var(--amber-text)" : "var(--accent-text)" }}
    >
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ background: admin ? "var(--amber)" : "var(--accent)" }}
      />
      {admin ? "Input admin" : "Crawler"}
    </span>
  );
}

export function Stat({
  label,
  value,
  sub,
}: {
  label: string;
  value: string | number;
  sub?: string;
}) {
  return (
    <div className="neu-sm px-4 py-3.5">
      <p className="label-xs">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums tracking-tight">
        {value}
      </p>
      {sub && <p className="text-[15px] text-[var(--ink-faint)]">{sub}</p>}
    </div>
  );
}
