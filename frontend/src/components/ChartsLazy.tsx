"use client";

import dynamic from "next/dynamic";

/**
 * Pembungkus next/dynamic untuk keempat chart di Charts.tsx (E9, perombakan
 * 1 September 2026). Sebelumnya Charts.tsx diimpor statis oleh KEDUA shell
 * (dulu app/page.tsx dan PanelMingguan.tsx), jadi recharts (+ family d3
 * yang dibawanya) selalu ada di bundle utama yang harus diunduh sebelum
 * hidrasi selesai, walau chart sendiri baru berguna setelah data tampil.
 *
 * `ssr: false` di sini sengaja: chart-chart ini murni presentasi data yang
 * SUDAH dihitung Server Component pemanggilnya, tidak ada konten yang
 * hilang kalau dirender belakangan di klien, dan recharts sendiri
 * memanipulasi ukuran lewat ResizeObserver yang butuh browser.
 *
 * Tinggi rangka HARUS sama dengan `className="h-XX w-full"` pembungkus
 * asli di Charts.tsx supaya tidak ada pergeseran tata letak (layout shift)
 * saat chart sungguhan menggantikannya.
 */
function rangka(tinggi: string) {
  return function Rangka() {
    return (
      <div className={`w-full ${tinggi} animate-pulse rounded-[12px] bg-[var(--surface-sunken)]`} />
    );
  };
}

export const TimelineChart = dynamic(
  () => import("./Charts").then((m) => m.TimelineChart),
  { ssr: false, loading: rangka("h-40") },
);

export const TrenNegaraChart = dynamic(
  () => import("./Charts").then((m) => m.TrenNegaraChart),
  { ssr: false, loading: rangka("h-40") },
);

export const NegaraChart = dynamic(
  () => import("./Charts").then((m) => m.NegaraChart),
  { ssr: false, loading: rangka("h-56") },
);

export const MatraChart = dynamic(
  () => import("./Charts").then((m) => m.MatraChart),
  { ssr: false, loading: rangka("h-40") },
);

export const KategoriTambahanChart = dynamic(
  () => import("./Charts").then((m) => m.KategoriTambahanChart),
  { ssr: false, loading: rangka("h-40") },
);
