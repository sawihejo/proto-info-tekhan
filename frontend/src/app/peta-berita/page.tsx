import BanerGalat from "@/components/BanerGalat";
import PetaBerita from "@/components/PetaBerita";
import { ambilAman, ambilBeritaRentang } from "@/lib/api";
import { META_DATA } from "@/lib/mock-data";

export default async function HalamanPetaBerita() {
  // Hanya rentang filter default yang dimuat di server. Rentang lain (2025,
  // "Semua data", atau tanggal bebas) dimuat dari backend oleh PetaBerita saat
  // filter tanggal diubah, jadi berita lama tidak lagi tersembunyi di balik
  // batas 300 berita terbaru.
  const { data, galat } = await ambilAman(
    ambilBeritaRentang(
      META_DATA.rentang_default.dari,
      META_DATA.rentang_default.sampai,
    ),
    { berita: [], jumlah: 0 },
  );

  // Diurutkan di server, sekali per request (E12, perombakan 1 September
  // 2026). Backend sudah ORDER BY tanggal_terbit DESC NULLS LAST
  // (routers/berita.py), tapi keBerita() (lib/api.ts) mengganti
  // tanggal_terbit yang null dengan tanggal_crawl saat memetakan ke bentuk
  // frontend, jadi urutan yang DILIHAT pengguna bisa berbeda dari urutan
  // yang dikirim database. Dulu pengurutan ini ada di PenyediaData
  // (lib/store.tsx) dan dijalankan ulang di peramban tiap kali identitas
  // context-nya berganti (yaitu tiap navigasi, karena layout.tsx dulu
  // mem-fetch ulang lalu meneruskan array baru).
  const urut = [...data.berita].sort((a, b) =>
    b.tanggal_terbit.localeCompare(a.tanggal_terbit),
  );

  return (
    <main className="flex flex-col gap-4 sm:gap-6">
      <BanerGalat pesan={galat} />
      <PetaBerita
        beritaAwal={urut}
        jumlahAwal={data.jumlah}
        dariAwal={META_DATA.rentang_default.dari}
        sampaiAwal={META_DATA.rentang_default.sampai}
      />
    </main>
  );
}
