"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Berita } from "@/lib/types";
import { LABEL_MATRA, MATRA_LIST, negaraByKode } from "@/lib/mock-data";

const AKSEN = "var(--accent)";

const tooltipStyle = {
  background: "var(--surface)",
  border: "none",
  borderRadius: 12,
  boxShadow: "4px 4px 10px var(--shadow-dark), -4px -4px 10px var(--shadow-light)",
  fontSize: 12,
  color: "var(--ink)",
} as const;

export function TimelineChart({ data }: { data: Berita[] }) {
  const perBulan = new Map<string, number>();
  for (const b of data) {
    const k = b.tanggal_terbit.slice(0, 7);
    perBulan.set(k, (perBulan.get(k) ?? 0) + 1);
  }
  const rows = [...perBulan.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([bulan, jumlah]) => ({
      bulan: new Date(`${bulan}-01`).toLocaleDateString("id-ID", {
        month: "short",
        year: "2-digit",
      }),
      jumlah,
    }));

  return (
    <div className="h-40 w-full">
      <ResponsiveContainer>
        <AreaChart data={rows} margin={{ top: 6, right: 6, bottom: 0, left: -24 }}>
          <defs>
            <linearGradient id="gradBerita" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={AKSEN} stopOpacity={0.45} />
              <stop offset="100%" stopColor={AKSEN} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid
            vertical={false}
            stroke="var(--shadow-dark)"
            strokeOpacity={0.35}
          />
          <XAxis
            dataKey="bulan"
            tick={{ fontSize: 10, fill: "var(--ink-faint)" }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            allowDecimals={false}
            tick={{ fontSize: 10, fill: "var(--ink-faint)" }}
            tickLine={false}
            axisLine={false}
            width={40}
          />
          <Tooltip contentStyle={tooltipStyle} cursor={{ opacity: 0.15 }} />
          <Area
            type="monotone"
            dataKey="jumlah"
            stroke={AKSEN}
            strokeWidth={2}
            fill="url(#gradBerita)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function NegaraChart({
  data,
  onPilih,
}: {
  data: Berita[];
  onPilih?: (kode: string) => void;
}) {
  const peta = new Map<string, number>();
  for (const b of data) peta.set(b.negara_kode, (peta.get(b.negara_kode) ?? 0) + 1);
  const rows = [...peta.entries()]
    .map(([kode, jumlah]) => ({
      kode,
      negara: negaraByKode(kode).nama,
      jumlah,
    }))
    .sort((a, b) => b.jumlah - a.jumlah);
  const maks = Math.max(1, ...rows.map((r) => r.jumlah));

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer>
        <BarChart
          data={rows}
          layout="vertical"
          margin={{ top: 2, right: 16, bottom: 0, left: 8 }}
        >
          <XAxis type="number" hide allowDecimals={false} />
          <YAxis
            type="category"
            dataKey="negara"
            tick={{ fontSize: 11, fill: "var(--ink-soft)" }}
            tickLine={false}
            axisLine={false}
            width={104}
          />
          <Tooltip contentStyle={tooltipStyle} cursor={{ opacity: 0.12 }} />
          <Bar
            dataKey="jumlah"
            radius={[6, 6, 6, 6]}
            barSize={11}
            onClick={(d) =>
              onPilih?.((d as unknown as { kode: string }).kode)
            }
            className={onPilih ? "cursor-pointer" : undefined}
          >
            {rows.map((r) => (
              <Cell
                key={r.kode}
                fill={r.kode === "IDN" ? "#e2943d" : AKSEN}
                fillOpacity={0.35 + (r.jumlah / maks) * 0.65}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function MatraChart({ data }: { data: Berita[] }) {
  // `matra` di sini dipakai sebagai label sumbu, jadi diisi teks yang
  // enak dibaca; pencocokan datanya tetap memakai nilai aslinya.
  const rows = MATRA_LIST.map((m) => ({
    matra: LABEL_MATRA[m],
    jumlah: data.filter((b) => b.matra === m).length,
  }));
  const maks = Math.max(1, ...rows.map((r) => r.jumlah));

  return (
    <div className="h-40 w-full">
      <ResponsiveContainer>
        <BarChart
          data={rows}
          layout="vertical"
          margin={{ top: 2, right: 12, bottom: 0, left: 8 }}
        >
          <XAxis type="number" hide allowDecimals={false} />
          <YAxis
            type="category"
            dataKey="matra"
            tick={{ fontSize: 11, fill: "var(--ink-soft)" }}
            tickLine={false}
            axisLine={false}
            width={68}
          />
          <Tooltip contentStyle={tooltipStyle} cursor={{ opacity: 0.12 }} />
          <Bar dataKey="jumlah" radius={[6, 6, 6, 6]} barSize={13}>
            {rows.map((r) => (
              <Cell
                key={r.matra}
                fill={AKSEN}
                fillOpacity={0.3 + (r.jumlah / maks) * 0.7}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
