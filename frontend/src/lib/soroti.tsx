import type { ReactNode } from "react";

/**
 * Menyorot nama alutsista di dalam teks simpulan/saran mingguan (panel
 * Monitoring Mingguan), supaya atasan langsung menangkap alutsista yang
 * sedang ramai dibicarakan tanpa membaca ulang seluruh paragraf.
 *
 * Sengaja TIDAK meminta AI menyisipkan format (mis. **bold**) di prompt:
 * keluaran model bebas-teks tidak bisa dijamin konsisten memakainya di
 * setiap kalimat. Istilah yang disorot di sini justru diambil dari
 * `top_alutsista`/`per_matra[matra].top_alutsista`, daftar nama entitas
 * yang SUDAH diekstrak dan dihitung murni dari database
 * (`hitung_top_alutsista`, backend/crawler/laporan_mingguan.py), bukan
 * ditebak ulang dari teks. Highlight jadi 100% konsisten dengan ranking
 * alutsista yang tampil di kartu yang sama.
 */

/** Escape karakter regex spesial supaya nama entitas bisa dipakai sebagai
 * pola literal. Nama alutsista sering memuat tanda yang berarti khusus
 * dalam regex, mis. "Su-57", "MQ-9", "AIM-120D(3)". */
function escapeRegex(teks: string): string {
  return teks.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * Bungkus tiap kemunculan `istilah` di dalam `teks` dengan <strong> (tebal
 * polos, tanpa latar warna - dicoba dengan latar aksen dulu tapi dianggap
 * terlalu ramai untuk paragraf sepanjang ini, jadi dilepas).
 *
 * Istilah diurutkan dari yang TERPANJANG dulu sebelum digabung jadi satu
 * regex alternation: kalau tidak, istilah pendek yang kebetulan jadi
 * substring istilah lain yang lebih panjang (mis. "F-16" di dalam "F-16V")
 * akan menyorot separuh nama saja. Pencocokan tanpa membedakan huruf
 * besar/kecil, tapi teks yang tersorot tetap memakai kapitalisasi ASLI dari
 * kalimat simpulan (bukan dari nama kanonik di daftar top alutsista),
 * karena ini murni pembungkusan tampilan, bukan penggantian teks AI.
 */
export function soroti(teks: string, istilah: string[]): ReactNode[] {
  const bersih = [...new Set(istilah.map((s) => s.trim()).filter((s) => s.length > 1))].sort(
    (a, b) => b.length - a.length,
  );
  if (bersih.length === 0) return [teks];

  const pola = new RegExp(`(${bersih.map(escapeRegex).join("|")})`, "gi");
  // String.split dengan regex BERGRUP menyisipkan bagian yang cocok ke
  // dalam hasil pada indeks ganjil, bagian tidak cocok di indeks genap.
  return teks.split(pola).map((potongan, i) =>
    i % 2 === 1 ? (
      <strong key={i} className="font-semibold text-[var(--ink)]">
        {potongan}
      </strong>
    ) : (
      potongan
    ),
  );
}
