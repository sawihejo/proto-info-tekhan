import type { Metadata } from "next";
import { Geist } from "next/font/google";
import "./globals.css";
import BanerGalat from "@/components/BanerGalat";
import TopBar from "@/components/TopBar";
import { ambilAman, ambilMeta } from "@/lib/api";
import { PenyediaSesi } from "@/lib/sesi";
import { ambilSesiServer } from "@/lib/sesi-server";
import { PenyediaTema, SKRIP_ANTI_FLASH } from "@/lib/theme";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Dashboard Berita Teknologi Pertahanan Internasional",
  description:
    "Prototipe dashboard OSINT berita teknologi pertahanan: Indonesia dan 10 negara mitra kerja sama militer, dengan peta dunia 2D interaktif dan ringkasan inti hasil AI.",
};

// Root layout (langkah 4i, perombakan rute 1 September 2026; ditambah sesi
// server-side saat login diwajibkan). Dulu mengambil SEMUA data dashboard
// di sini (berita, sumber, laporan mingguan, tren negara) lewat
// PenyediaData, dan itu berjalan di SETIAP navigasi termasuk ke rute yang
// tidak memakai satu pun datanya. Sekarang layout hanya mengambil `meta`
// (satu-satunya hal yang TopBar butuh di semua halaman, crawl_terakhir) dan
// `sesi` (identitas pemakai, dioper ke PenyediaSesi lalu dibaca TopBar lewat
// context useSesi()), tiap rute
// (/, /peta-berita, /tentang-data) mengambil data berita/laporannya sendiri
// lewat Server Component masing-masing.
//
// `sesi` di sini SELALU null kalau proxy.ts sudah mengarahkan pengguna
// tanpa cookie ke /masuk lebih dulu, layout ini TIDAK melakukan redirect
// sendiri (itu tugas proxy.ts dan admin/layout.tsx), supaya halaman /masuk
// itu sendiri (yang juga memakai layout ini) tidak ikut redirect ke dirinya
// sendiri.
export default async function RootLayout({ children }: LayoutProps<"/">) {
  const [{ data: meta, galat }, sesi] = await Promise.all([
    ambilAman(ambilMeta(), null),
    ambilSesiServer(),
  ]);

  return (
    <html
      lang="id"
      className={`${geistSans.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <head>
        {/* Sinkron, sebelum hydrate, cegah kedipan tema salah saat load. */}
        <script dangerouslySetInnerHTML={{ __html: SKRIP_ANTI_FLASH }} />
      </head>
      <body className="flex min-h-full flex-col" suppressHydrationWarning>
        <PenyediaTema>
          <PenyediaSesi sesiAwal={sesi}>
            <div className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-4 sm:px-6 sm:py-6 lg:px-8">
              <TopBar crawlTerakhir={meta?.crawl_terakhir ?? null} />
              <BanerGalat pesan={galat} />
              {children}
              <footer className="mt-8 pb-2 text-center text-[15px] text-[var(--ink-faint)]">
                Prototipe akademik · ringkasan dihasilkan AI dan dapat memuat
                kekeliruan, periksa selalu ke sumber aslinya.
              </footer>
            </div>
          </PenyediaSesi>
        </PenyediaTema>
      </body>
    </html>
  );
}
