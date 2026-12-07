"use client";

import { useEffect, useRef, useState } from "react";

export interface OpsiDropdown {
  kode: string;
  label: string;
  title?: string;
}

interface Props {
  label: string;
  opsi: OpsiDropdown[];
  terpilih: string[];
  onUbah: (next: string[]) => void;
  /** Teks tombol saat semua opsi terpilih. Default: "Semua {label}". */
  labelSemua?: string;
}

/**
 * Dropdown multi-select hemat tempat, pengganti deretan Pill panjang.
 * Ditulis manual (bukan library) supaya konsisten dengan gaya komponen lain
 * di proyek ini (Pill, Card, dst. juga hand-rolled, tanpa Radix/Headless UI).
 */
export default function Dropdown({
  label,
  opsi,
  terpilih,
  onUbah,
  labelSemua,
}: Props) {
  const [buka, setBuka] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!buka) return;
    const tutupLuar = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setBuka(false);
      }
    };
    const tutupEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setBuka(false);
    };
    document.addEventListener("mousedown", tutupLuar);
    document.addEventListener("keydown", tutupEsc);
    return () => {
      document.removeEventListener("mousedown", tutupLuar);
      document.removeEventListener("keydown", tutupEsc);
    };
  }, [buka]);

  const semuaTerpilih = terpilih.length === opsi.length;
  const toggle = (kode: string) =>
    onUbah(
      terpilih.includes(kode)
        ? terpilih.filter((k) => k !== kode)
        : [...terpilih, kode],
    );

  const ringkasan = semuaTerpilih
    ? (labelSemua ?? `Semua ${label.toLowerCase()}`)
    : terpilih.length === 0
      ? `Tidak ada ${label.toLowerCase()}`
      : terpilih.length === 1
        ? (opsi.find((o) => o.kode === terpilih[0])?.label ?? terpilih[0])
        : `${terpilih.length} ${label.toLowerCase()} dipilih`;

  return (
    <div ref={wrapRef} className="relative">
      <button
        type="button"
        onClick={() => setBuka((v) => !v)}
        aria-expanded={buka}
        aria-haspopup="true"
        data-active={buka || !semuaTerpilih ? "true" : "false"}
        className="neu-in neu-press flex cursor-pointer items-center gap-2 px-3 py-1.5 text-xs font-medium text-[var(--ink)]"
      >
        <span className="max-w-[38vw] truncate sm:max-w-none">
          {ringkasan}
        </span>
        <span
          aria-hidden
          className="text-[13px] text-[var(--ink-faint)] transition-transform"
          style={{ transform: buka ? "rotate(180deg)" : "none" }}
        >
          ▼
        </span>
      </button>

      {buka && (
        <div className="neu absolute top-[calc(100%+8px)] left-0 z-20 w-64 max-w-[85vw] p-2">
          <div className="mb-1 flex items-center justify-between px-1.5 py-1">
            <span className="label-xs">{label}</span>
            <button
              type="button"
              onClick={() => onUbah(semuaTerpilih ? [] : opsi.map((o) => o.kode))}
              className="cursor-pointer text-[15px] font-semibold text-[var(--accent-text)]"
            >
              {semuaTerpilih ? "Bersihkan" : "Pilih semua"}
            </button>
          </div>
          <ul className="scroll-slim flex max-h-64 flex-col gap-0.5 overflow-y-auto">
            {opsi.map((o) => {
              const aktif = terpilih.includes(o.kode);
              return (
                <li key={o.kode}>
                  <button
                    type="button"
                    title={o.title}
                    onClick={() => toggle(o.kode)}
                    className="flex w-full cursor-pointer items-center gap-2.5 rounded-[10px] px-2 py-1.5 text-left text-xs hover:bg-[var(--surface-2)]"
                  >
                    <span
                      aria-hidden
                      data-active={aktif ? "true" : "false"}
                      className="neu-in flex h-4 w-4 shrink-0 items-center justify-center rounded-[6px] text-[13px] text-transparent data-[active=true]:text-[var(--accent-text)]"
                    >
                      ✓
                    </span>
                    <span className="truncate">{o.label}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
