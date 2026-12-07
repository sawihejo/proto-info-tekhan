"use client";

import type { Berita } from "@/lib/types";
import { LABEL_BENTUK, labelKlasifikasiOperasi } from "@/lib/mock-data";
import { negaraByKode } from "@/lib/mock-data";
import { BadgeAsal, Tag } from "./ui";

const fmt = (iso: string) =>
  new Date(iso).toLocaleDateString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });

export default function NewsList({
  data,
  terpilih,
  onPilih,
}: {
  data: Berita[];
  terpilih: string | null;
  onPilih: (id: string) => void;
}) {
  if (data.length === 0) {
    return (
      <div className="neu-in flex h-40 items-center justify-center px-6 text-center text-xs text-[var(--ink-soft)]">
        Tidak ada berita yang cocok dengan filter saat ini.
      </div>
    );
  }

  return (
    <ul className="scroll-slim flex max-h-[560px] flex-col gap-3 overflow-y-auto pr-1">
      {data.map((b) => {
        const aktif = b.id === terpilih;
        return (
          <li key={b.id}>
            <button
              type="button"
              onClick={() => onPilih(b.id)}
              data-active={aktif ? "true" : "false"}
              className="neu-flat neu-press w-full cursor-pointer rounded-[18px] p-4 text-left"
            >
              <div className="flex items-center gap-2">
                <span className="text-[15px] font-semibold tracking-wide text-[var(--accent-text)]">
                  {negaraByKode(b.negara_kode).nama.toUpperCase()}
                </span>
                {b.negara_terlibat.includes("IDN") &&
                  b.negara_kode !== "IDN" && (
                    <span className="text-[15px] font-medium text-[var(--amber-text)]">
                      terkait Indonesia
                    </span>
                  )}
                <span className="ml-auto text-[15px] text-[var(--ink-faint)]">
                  {fmt(b.tanggal_terbit)}
                </span>
              </div>
              <p className="mt-1.5 text-sm leading-snug font-medium">
                {b.judul}
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-1.5">
                <Tag>{labelKlasifikasiOperasi(b)}</Tag>
                <Tag>{LABEL_BENTUK[b.bentuk]}</Tag>
                <BadgeAsal asal={b.asal_input} />
                <span className="ml-auto text-[15px] tabular-nums text-[var(--ink-faint)]">
                  {b.nama_media}
                </span>
              </div>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
