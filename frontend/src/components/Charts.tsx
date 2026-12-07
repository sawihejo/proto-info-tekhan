"use client";

import { memo } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Berita, TitikTrenNegara } from "@/lib/types";
import {
  KATEGORI_TAMBAHAN_LIST,
  LABEL_KATEGORI_TAMBAHAN,
  LABEL_MATRA,
  MATRA_LIST,
  negaraByKode,
} from "@/lib/mock-data";

const AKSEN = "var(--accent)";
const AMBER = "var(--amber)";

const tooltipStyle = {
  background: "var(--surface)",
  border: "none",
  borderRadius: 12,
  boxShadow: "4px 4px 10px var(--shadow-dark), -4px -4px 10px var(--shadow-light)",
  fontSize: 14,
  color: "var(--ink)",
} as const;

export const TimelineChart = memo(function TimelineChart({
  data,
}: {
  data: Berita[];
}) {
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
        <AreaChart data={rows} margin={{ top: 6, right: 6, bottom: 0, left: 0 }}>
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
            tick={{ fontSize: 12, fill: "var(--ink-faint)" }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            allowDecimals={false}
            tick={{ fontSize: 12, fill: "var(--ink-faint)" }}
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
});

/**
 * Tren mingguan per negara, panel monitoring mingguan.
 *
 * Selalu menampilkan garis "Semua negara" (total, resesif/putus-putus,
 * fungsinya cuma jadi acuan skala) sebagai satu-satunya seri kalau tidak ada
 * negara difilter. Saat `negaraDipilih` diisi, satu garis kedua ditambahkan
 * untuk negara itu, memakai warna solid supaya identitasnya menonjol dari
 * garis acuan. Dua seri maksimum sekaligus, sengaja bukan satu garis per
 * negara (bisa sampai 11) supaya tetap terbaca tanpa legenda warna-warni.
 */
export const TrenNegaraChart = memo(function TrenNegaraChart({
  data,
  negaraDipilih,
}: {
  data: TitikTrenNegara[];
  negaraDipilih: string | null;
}) {
  const rows = data.map((t) => ({
    minggu: new Date(t.periode_mulai).toLocaleDateString("id-ID", {
      day: "2-digit",
      month: "short",
    }),
    total: t.total,
    terpilih: negaraDipilih ? (t.per_negara[negaraDipilih] ?? 0) : undefined,
  }));
  const warnaTerpilih = negaraDipilih === "IDN" ? AMBER : AKSEN;

  return (
    <div className="h-40 w-full">
      <ResponsiveContainer>
        <LineChart data={rows} margin={{ top: 6, right: 6, bottom: 0, left: 0 }}>
          <CartesianGrid
            vertical={false}
            stroke="var(--shadow-dark)"
            strokeOpacity={0.35}
          />
          <XAxis
            dataKey="minggu"
            tick={{ fontSize: 12, fill: "var(--ink-faint)" }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            allowDecimals={false}
            tick={{ fontSize: 12, fill: "var(--ink-faint)" }}
            tickLine={false}
            axisLine={false}
            width={38}
          />
          <Tooltip contentStyle={tooltipStyle} cursor={{ opacity: 0.15 }} />
          <Line
            type="monotone"
            dataKey="total"
            name="Semua negara"
            stroke={AKSEN}
            strokeOpacity={negaraDipilih ? 0.35 : 0.9}
            strokeWidth={2}
            strokeDasharray={negaraDipilih ? "4 4" : undefined}
            dot={false}
          />
          {negaraDipilih && (
            <Line
              type="monotone"
              dataKey="terpilih"
              name={negaraDipilih}
              stroke={warnaTerpilih}
              strokeWidth={2}
              dot={{ r: 3, fill: warnaTerpilih, strokeWidth: 0 }}
              activeDot={{ r: 4 }}
            />
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
});

export const NegaraChart = memo(function NegaraChart({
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
            tick={{ fontSize: 13, fill: "var(--ink-soft)" }}
            tickLine={false}
            axisLine={false}
            width={120}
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
});

export const MatraChart = memo(function MatraChart({ data }: { data: Berita[] }) {
  // Satu lintasan hitung, bukan tiga (E13, perombakan 1 September 2026):
  // sebelumnya `data.filter((b) => b.matra === m).length` dipanggil sekali
  // PER MATRA di dalam .map(), jadi array yang sama (bisa sampai 300 baris)
  // di-scan penuh untuk satu chart. Map hitung tunggal cukup satu
  // lintasan O(n), lalu MATRA_LIST.map() tinggal membaca hasilnya,
  // hasilnya identik (tiga baris tetap, termasuk yang nol).
  //
  // `b.matra` bisa null (berita berkategori tambahan, bukan matra),
  // dilewati di sini, chart ini murni tiga matra doktrinal. Lihat
  // KategoriTambahanChart di bawah untuk siber/lintas-matra/kebijakan-umum.
  const hitung = new Map<string, number>();
  for (const b of data) {
    if (b.matra) hitung.set(b.matra, (hitung.get(b.matra) ?? 0) + 1);
  }
  // `matra` di sini dipakai sebagai label sumbu, jadi diisi teks yang
  // enak dibaca; pencocokan datanya tetap memakai nilai aslinya.
  const rows = MATRA_LIST.map((m) => ({
    matra: LABEL_MATRA[m],
    jumlah: hitung.get(m) ?? 0,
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
            tick={{ fontSize: 13, fill: "var(--ink-soft)" }}
            tickLine={false}
            axisLine={false}
            width={82}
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
});

/** Distribusi kategori tambahan (siber/lintas-matra/kebijakan-umum), bukan
 * matra, dipisah dari MatraChart di atas supaya tidak diperlakukan setara
 * dengan tiga matra doktrinal. Struktur identik MatraChart, cuma sumber
 * datanya `b.kategori_tambahan` bukan `b.matra`. */
export const KategoriTambahanChart = memo(function KategoriTambahanChart({
  data,
}: {
  data: Berita[];
}) {
  const hitung = new Map<string, number>();
  for (const b of data) {
    if (b.kategori_tambahan)
      hitung.set(b.kategori_tambahan, (hitung.get(b.kategori_tambahan) ?? 0) + 1);
  }
  const rows = KATEGORI_TAMBAHAN_LIST.map((k) => ({
    kategori: LABEL_KATEGORI_TAMBAHAN[k],
    jumlah: hitung.get(k) ?? 0,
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
            dataKey="kategori"
            tick={{ fontSize: 13, fill: "var(--ink-soft)" }}
            tickLine={false}
            axisLine={false}
            width={92}
          />
          <Tooltip contentStyle={tooltipStyle} cursor={{ opacity: 0.12 }} />
          <Bar dataKey="jumlah" radius={[6, 6, 6, 6]} barSize={13}>
            {rows.map((r) => (
              <Cell
                key={r.kategori}
                fill={AMBER}
                fillOpacity={0.3 + (r.jumlah / maks) * 0.7}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
});
