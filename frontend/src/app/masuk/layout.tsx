import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Masuk · Dashboard Berita Teknologi Pertahanan",
  description:
    "Login wajib untuk mengakses dashboard OSINT berita teknologi pertahanan.",
};

export default function MasukLayout({ children }: { children: ReactNode }) {
  return children;
}
