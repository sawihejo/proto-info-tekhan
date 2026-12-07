import BanerGalat from "@/components/BanerGalat";
import PanelMingguan from "@/components/PanelMingguan";
import {
  ambilAman,
  ambilBeritaRentang,
  ambilLaporanMingguanTerbaru,
  ambilTrenNegara,
} from "@/lib/api";
import { ambilSesiServer } from "@/lib/sesi-server";
import type { BeritaPeriode } from "@/lib/api-client";

// Halaman Monitoring (langkah 4f/4h/5c, perombakan rute 1 September 2026).
// Server Component murni: mengambil laporanMingguan dan trenNegara sendiri,
// tidak lagi lewat context useToko() seperti sebelum rute dipecah.
export default async function HalamanMonitoring() {
  const [
    { data: laporanMingguan, galat: galatLaporan },
    { data: trenNegara, galat: galatTren },
    sesi,
  ] = await Promise.all([
    ambilAman(ambilLaporanMingguanTerbaru(), null),
    ambilAman(ambilTrenNegara(), null),
    ambilSesiServer(),
  ]);

  // Dua gelombang, bukan satu Promise.all: rentang tanggal daftar berita
  // "minggu ini" baru diketahui SETELAH laporan terbaru diambil, karena
  // dari/sampai-nya persis periode_mulai/periode_selesai laporan itu.
  // Backend belum punya endpoint "artikel per minggu" (routers/mingguan.py
  // agregat semua), jadi putaran kedua ini memang tak terhindarkan,
  // ambilBeritaRentang memakai /api/berita yang sudah mendukung dari/sampai,
  // dan ikut membawa jumlah TERSIMPAN supaya pemotongan batas muat terlihat.
  const { data: beritaMinggu, galat: galatBerita }: {
    data: BeritaPeriode;
    galat: string | null;
  } = laporanMingguan
    ? await ambilAman(
        ambilBeritaRentang(laporanMingguan.periode_mulai, laporanMingguan.periode_selesai),
        { berita: [], jumlah: 0 },
      )
    : { data: { berita: [], jumlah: 0 }, galat: null };

  return (
    <main className="flex flex-col gap-4 sm:gap-6">
      <BanerGalat pesan={galatLaporan ?? galatTren ?? galatBerita} />
      <PanelMingguan
        laporanMingguan={laporanMingguan}
        trenNegara={trenNegara}
        beritaMinggu={beritaMinggu.berita}
        jumlahBeritaMinggu={beritaMinggu.jumlah}
        peran={sesi?.role ?? null}
      />
    </main>
  );
}
