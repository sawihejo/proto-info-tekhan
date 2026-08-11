import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Tentang Data · Dashboard Berita Teknologi Pertahanan",
  description:
    "Transparansi sumber, cakupan, metode pengumpulan data, asal input berita, dan disclaimer ringkasan yang dihasilkan AI.",
};

export default function TentangDataLayout({
  children,
}: {
  children: ReactNode;
}) {
  return children;
}
