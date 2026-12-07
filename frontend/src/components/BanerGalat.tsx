/**
 * Baner galat pengambilan data, dipakai tiap halaman Server Component yang
 * mengambil datanya sendiri (langkah 4, perombakan rute 1 September 2026).
 *
 * Dulu satu baner ini hidup di layout.tsx dan mencakup galat dari SEMUA
 * data yang diambil di sana sekaligus. Sekarang tiap rute mengambil datanya
 * sendiri, jadi tiap rute juga menampilkan baner galatnya sendiri,
 * ditampilkan, bukan ditelan diam-diam: dashboard kosong tanpa penjelasan
 * terbaca seperti "belum ada berita", padahal sebenarnya backend tidak
 * terjangkau.
 */
export default function BanerGalat({ pesan }: { pesan: string | null }) {
  if (!pesan) return null;
  return (
    <div className="neu-in mb-4 rounded-xl px-4 py-3 text-xs text-[var(--ink-soft)]">
      <strong className="text-[var(--ink)]">
        Data tidak dapat dimuat dari backend.
      </strong>{" "}
      Pastikan API berjalan di{" "}
      <code>{process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}</code>.
      <span className="mt-1 block opacity-70">{pesan}</span>
    </div>
  );
}
