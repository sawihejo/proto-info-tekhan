import type { Berita } from "@/lib/types";
import { LABEL_BENTUK, labelKlasifikasiOperasi, negaraByKode } from "@/lib/mock-data";
import { BadgeAsal, Tag } from "./ui";

const fmt = (iso: string) =>
  new Date(iso).toLocaleDateString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });

/**
 * Daftar berita minggu ini di halaman Monitoring (langkah 5, perombakan
 * rute 1 September 2026). SENGAJA bukan NewsList: NewsList menuntut
 * `terpilih`/`onPilih` dan berpasangan dengan NewsDetail, yang tidak ada
 * di halaman ini. Tiap item di sini langsung membuka sumber asli di tab
 * baru, bukan mengunci pilihan untuk panel ringkasan.
 */
export default function DaftarBeritaMingguan({
  data,
  memuat,
}: {
  data: Berita[];
  memuat: boolean;
}) {
  if (memuat) {
    return (
      <div className="neu-in flex h-40 items-center justify-center px-6 text-center text-[16px] text-[var(--ink-soft)]">
        Memuat berita periode ini…
      </div>
    );
  }

  if (data.length === 0) {
    return (
      <div className="neu-in flex h-40 items-center justify-center px-6 text-center text-[16px] text-[var(--ink-soft)]">
        Tidak ada berita pada kategori ini untuk periode ini.
      </div>
    );
  }

  return (
    <ul className="scroll-slim flex max-h-[420px] flex-col gap-3 overflow-y-auto pr-1">
      {data.map((b) => (
        <li key={b.id}>
          <a
            href={b.url}
            target="_blank"
            rel="noopener noreferrer"
            className="neu-flat neu-press block w-full rounded-[18px] p-4"
          >
            <div className="flex items-center gap-2">
              <span className="text-[15px] font-semibold tracking-wide text-[var(--accent-text)]">
                {negaraByKode(b.negara_kode).nama.toUpperCase()}
              </span>
              {b.negara_terlibat.includes("IDN") && b.negara_kode !== "IDN" && (
                <span className="text-[15px] font-medium text-[var(--amber-text)]">
                  terkait Indonesia
                </span>
              )}
              <span className="ml-auto text-[15px] text-[var(--ink-faint)]">
                {fmt(b.tanggal_terbit)}
              </span>
            </div>
            <p className="mt-1.5 text-[18px] leading-snug font-medium">
              {b.judul}
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-1.5">
              <Tag>{labelKlasifikasiOperasi(b)}</Tag>
              <Tag>{LABEL_BENTUK[b.bentuk]}</Tag>
              <BadgeAsal asal={b.asal_input} />
              <span className="ml-auto text-[15px] tabular-nums text-[var(--ink-faint)]">
                {b.nama_media} ↗
              </span>
            </div>
          </a>
        </li>
      ))}
    </ul>
  );
}
