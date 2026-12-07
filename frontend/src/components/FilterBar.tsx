"use client";

import {
  KATEGORI_TAMBAHAN_LIST,
  LABEL_KATEGORI_TAMBAHAN,
  LABEL_MATRA,
  MATRA_LIST,
  META_DATA,
  NEGARA,
} from "@/lib/mock-data";
import type { Filters, KategoriTambahan, Matra } from "@/lib/types";
import { Pill } from "./ui";
import Dropdown from "./Dropdown";

const OPSI_NEGARA = NEGARA.map((n) => ({
  kode: n.kode,
  label: n.nama,
  title: n.konteks,
}));

interface Props {
  filters: Filters;
  setFilters: (f: Filters) => void;
  onReset: () => void;
}

const PRESET = [
  {
    label: "2026 (default)",
    dari: META_DATA.rentang_default.dari,
    sampai: META_DATA.rentang_default.sampai,
  },
  { label: "2025", dari: "2025-01-01", sampai: "2025-12-31" },
  {
    label: "Semua data",
    dari: META_DATA.rentang_data.dari,
    sampai: META_DATA.rentang_data.sampai,
  },
];

export default function FilterBar({ filters, setFilters, onReset }: Props) {
  const toggleMatra = (m: Matra) =>
    setFilters({
      ...filters,
      matra: filters.matra.includes(m)
        ? filters.matra.filter((x) => x !== m)
        : [...filters.matra, m],
    });

  const toggleKategoriTambahan = (k: KategoriTambahan) =>
    setFilters({
      ...filters,
      kategoriTambahan: filters.kategoriTambahan.includes(k)
        ? filters.kategoriTambahan.filter((x) => x !== k)
        : [...filters.kategoriTambahan, k],
    });

  return (
    <div className="neu flex flex-col gap-4 p-4">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="label-xs">Periode</span>
          <div className="neu-in flex items-center gap-2 px-3 py-1.5">
            <input
              type="date"
              value={filters.dari}
              min={META_DATA.rentang_data.dari}
              max={META_DATA.rentang_data.sampai}
              onChange={(e) => setFilters({ ...filters, dari: e.target.value })}
              className="bg-transparent text-xs text-[var(--ink)] outline-none"
            />
            <span className="text-[var(--ink-faint)]">-</span>
            <input
              type="date"
              value={filters.sampai}
              min={META_DATA.rentang_data.dari}
              max={META_DATA.rentang_data.sampai}
              onChange={(e) =>
                setFilters({ ...filters, sampai: e.target.value })
              }
              className="bg-transparent text-xs text-[var(--ink)] outline-none"
            />
          </div>
          <div className="flex gap-1.5">
            {PRESET.map((p) => (
              <Pill
                key={p.label}
                active={filters.dari === p.dari && filters.sampai === p.sampai}
                onClick={() =>
                  setFilters({ ...filters, dari: p.dari, sampai: p.sampai })
                }
              >
                {p.label}
              </Pill>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="label-xs">Matra</span>
          {MATRA_LIST.map((m) => (
            <Pill
              key={m}
              active={filters.matra.includes(m)}
              onClick={() => toggleMatra(m)}
            >
              {LABEL_MATRA[m]}
            </Pill>
          ))}
        </div>

        {/* Baris terpisah dari Matra (bukan disatukan): siber/lintas-matra/
            kebijakan-umum bukan matra TNI, dan menaruhnya di baris sendiri
            membuat pemisahan konseptual itu terlihat dari tata letak, bukan
            cuma dari kode. */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="label-xs">Kategori Tambahan</span>
          {KATEGORI_TAMBAHAN_LIST.map((k) => (
            <Pill
              key={k}
              active={filters.kategoriTambahan.includes(k)}
              onClick={() => toggleKategoriTambahan(k)}
            >
              {LABEL_KATEGORI_TAMBAHAN[k]}
            </Pill>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="label-xs">Negara</span>
          <Dropdown
            label="Negara"
            opsi={OPSI_NEGARA}
            terpilih={filters.negara}
            onUbah={(negara) => setFilters({ ...filters, negara })}
          />
        </div>

        <button
          type="button"
          onClick={onReset}
          className="neu-flat neu-press ml-auto cursor-pointer rounded-full px-4 py-1.5 text-xs font-medium text-[var(--ink-soft)]"
        >
          Atur ulang
        </button>
      </div>
    </div>
  );
}
