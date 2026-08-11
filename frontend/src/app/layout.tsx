import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import TopBar from "@/components/TopBar";
import { PenyediaData } from "@/lib/store";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Dashboard Berita Teknologi Pertahanan Internasional",
  description:
    "Prototipe dashboard OSINT berita teknologi pertahanan (Indonesia, Amerika Serikat, Iran) dengan globe 3D interaktif dan ringkasan 5W1H.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="id"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col">
        <PenyediaData>
          <div className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
            <TopBar />
            {children}
            <footer className="mt-8 pb-2 text-center text-[11px] text-[var(--ink-faint)]">
              Prototipe akademik · seluruh data pada tampilan ini masih data
              contoh (dummy) dan belum terhubung ke backend FastAPI.
            </footer>
          </div>
        </PenyediaData>
      </body>
    </html>
  );
}
