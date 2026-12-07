import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Peta Berita · Dashboard Berita Teknologi Pertahanan",
  description:
    "Peta dunia 2D sebaran berita teknologi pertahanan dan jaringan kerja sama Indonesia dengan 10 negara mitra, lengkap dengan filter, daftar berita, dan ringkasan AI.",
};

export default function PetaBeritaLayout({ children }: { children: ReactNode }) {
  return children;
}
