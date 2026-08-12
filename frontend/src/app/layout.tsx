import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import TopBar from "@/components/TopBar";
import { PenyediaData } from "@/lib/store";
import { PenyediaTema, SKRIP_ANTI_FLASH } from "@/lib/theme";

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
      suppressHydrationWarning
    >
      <head>
        {/* Sinkron, sebelum hydrate — cegah kedipan tema salah saat load. */}
        <script dangerouslySetInnerHTML={{ __html: SKRIP_ANTI_FLASH }} />
      </head>
      <body className="flex min-h-full flex-col" suppressHydrationWarning>
        <PenyediaTema>
          <PenyediaData>
            <div className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-4 sm:px-6 sm:py-6 lg:px-8">
              <TopBar />
              {children}
              <footer className="mt-8 pb-2 text-center text-[11px] text-[var(--ink-faint)]">
                Prototipe akademik · seluruh data pada tampilan ini masih data
                contoh (dummy) dan belum terhubung ke backend FastAPI.
              </footer>
            </div>
          </PenyediaData>
        </PenyediaTema>
      </body>
    </html>
  );
}
