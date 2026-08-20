import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import TopBar from "@/components/TopBar";
import { ambilAman, ambilBerita, ambilMeta, ambilSumber } from "@/lib/api";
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
    "Prototipe dashboard OSINT berita teknologi pertahanan: Indonesia dan 10 negara mitra kerja sama militer, dengan globe 3D interaktif dan ringkasan inti hasil AI.",
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  // Diambil di layout, bukan di tiap halaman: dashboard, halaman detail, dan
  // panel admin memakai kumpulan berita yang sama, dan mengambilnya sekali di
  // sini membuat berpindah halaman tidak memicu pengambilan ulang.
  const [{ data: berita, galat }, { data: meta }, { data: sumber }] =
    await Promise.all([
      ambilAman(ambilBerita(), []),
      ambilAman(ambilMeta(), null),
      ambilAman(ambilSumber(), []),
    ]);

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
          <PenyediaData beritaDasar={berita} meta={meta} sumber={sumber}>
            <div className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-4 sm:px-6 sm:py-6 lg:px-8">
              <TopBar />
              {galat && (
                // Ditampilkan, bukan ditelan diam-diam: dashboard kosong tanpa
                // penjelasan terbaca seperti "belum ada berita", padahal
                // sebenarnya backend tidak terjangkau.
                <div className="neu-in mb-4 rounded-xl px-4 py-3 text-xs text-[var(--ink-soft)]">
                  <strong className="text-[var(--ink)]">
                    Data tidak dapat dimuat dari backend.
                  </strong>{" "}
                  Pastikan API berjalan di{" "}
                  <code>{process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}</code>.
                  <span className="mt-1 block opacity-70">{galat}</span>
                </div>
              )}
              {children}
              <footer className="mt-8 pb-2 text-center text-[11px] text-[var(--ink-faint)]">
                Prototipe akademik · ringkasan dihasilkan AI dan dapat memuat
                kekeliruan — periksa selalu ke sumber aslinya.
              </footer>
            </div>
          </PenyediaData>
        </PenyediaTema>
      </body>
    </html>
  );
}
