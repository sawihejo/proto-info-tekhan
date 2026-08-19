"use client";

import { useEffect, useRef } from "react";
import NewsDetail from "./NewsDetail";
import type { Berita } from "@/lib/types";

/**
 * Ringkasan sebagai panel dari bawah — HANYA untuk layar di bawah `lg`.
 *
 * Di layar lebar, ringkasan tampil berdampingan dengan daftar (lihat
 * app/page.tsx) sehingga memilih berita lain tidak perlu buka-tutup apa pun.
 * Susunan berdampingan itu tidak muat di ponsel, dan di sanalah sheet ini
 * mengambil alih.
 *
 * Dibuat sendiri, bukan memakai pustaka dialog, mengikuti kebiasaan proyek
 * ini (Dropdown, Pill, Card semuanya buatan sendiri). Konsekuensinya perilaku
 * yang biasanya "gratis" dari pustaka harus ditangani manual di sini: tombol
 * Escape, klik latar, dan mengunci gulir halaman di belakang.
 */
export default function SheetRingkasan({
  berita,
  onTutup,
}: {
  berita: Berita | null;
  onTutup: () => void;
}) {
  const panelRef = useRef<HTMLDivElement>(null);
  const terbuka = berita !== null;

  useEffect(() => {
    if (!terbuka) return;

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onTutup();
    };
    window.addEventListener("keydown", onKey);

    // Kunci gulir halaman di belakang. Tanpa ini, menggulir isi sheet sampai
    // mentok akan meneruskan gulirannya ke halaman di baliknya, dan posisi
    // daftar berita ikut bergeser tanpa disengaja.
    const gulirSemula = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    // Pindahkan fokus ke panel supaya pembaca layar mengumumkan isinya dan
    // Escape langsung bekerja tanpa pengguna harus mengeklik dulu.
    panelRef.current?.focus();

    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = gulirSemula;
    };
  }, [terbuka, onTutup]);

  if (!terbuka) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-end lg:hidden" role="dialog" aria-modal="true">
      {/* Latar gelap — diklik untuk menutup, sesuai kebiasaan sheet di ponsel. */}
      <button
        type="button"
        aria-label="Tutup ringkasan"
        onClick={onTutup}
        className="absolute inset-0 bg-black/45 backdrop-blur-[2px]"
      />

      <div
        ref={panelRef}
        tabIndex={-1}
        className="neu relative max-h-[85vh] w-full overflow-y-auto rounded-t-2xl p-4 pb-8 outline-none"
      >
        <div className="mb-3 flex items-start justify-between gap-3">
          <div>
            <p className="label-xs">Ringkasan berita</p>
            <p className="mt-0.5 text-[11px] text-[var(--ink-soft)]">
              Paragraf padu hasil ekstraksi 5W1H.
            </p>
          </div>
          <button
            type="button"
            onClick={onTutup}
            className="neu-press shrink-0 rounded-full px-3 py-1.5 text-xs font-semibold"
          >
            Tutup
          </button>
        </div>

        <NewsDetail berita={berita} />
      </div>
    </div>
  );
}
