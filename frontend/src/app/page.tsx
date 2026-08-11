"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
import FilterBar from "@/components/FilterBar";
import NewsList from "@/components/NewsList";
import NewsDetail from "@/components/NewsDetail";
import { MatraChart, NegaraChart, TimelineChart } from "@/components/Charts";
import { Card, SectionTitle, Stat } from "@/components/ui";
import { MATRA_LIST, META_DATA, NEGARA, negaraByKode } from "@/lib/mock-data";
import { useToko } from "@/lib/store";
import type { Filters } from "@/lib/types";

// Globe memakai Three.js → hanya di browser.
const GlobeView = dynamic(() => import("@/components/GlobeView"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full items-center justify-center text-xs text-[var(--ink-soft)]">
      Memuat globe…
    </div>
  ),
});

/** Filter default: 2026 (brief v2 §2), dapat digeser ke 2025 lewat preset. */
const FILTER_AWAL: Filters = {
  dari: META_DATA.rentang_default.dari,
  sampai: META_DATA.rentang_default.sampai,
  matra: [...MATRA_LIST],
  negara: NEGARA.map((n) => n.kode),
};

export default function DashboardPage() {
  const { berita } = useToko();
  const [filters, setFilters] = useState<Filters>(FILTER_AWAL);
  const [hoverNegara, setHoverNegara] = useState<string | null>(null);
  const [negaraAktif, setNegaraAktif] = useState<string | null>(null);
  const [beritaAktif, setBeritaAktif] = useState<string | null>(null);
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const set = () => setDark(mq.matches);
    set();
    mq.addEventListener("change", set);
    return () => mq.removeEventListener("change", set);
  }, []);

  const terfilter = useMemo(
    () =>
      berita.filter(
        (b) =>
          b.tanggal_terbit >= filters.dari &&
          b.tanggal_terbit <= filters.sampai &&
          filters.matra.includes(b.matra) &&
          filters.negara.includes(b.negara_kode),
      ),
    [berita, filters],
  );

  const hitung = useMemo(() => {
    const h: Record<string, number> = {};
    for (const b of terfilter) h[b.negara_kode] = (h[b.negara_kode] ?? 0) + 1;
    return h;
  }, [terfilter]);

  // Busur globe: relasi kerja sama Indonesia ↔ negara mitra pada data terfilter.
  const busur = useMemo(() => {
    const m: Record<string, number> = {};
    for (const b of terfilter) {
      if (b.negara_kode !== "IDN" && b.negara_terlibat.includes("IDN"))
        m[b.negara_kode] = (m[b.negara_kode] ?? 0) + 1;
    }
    return Object.entries(m).map(([kode, jumlah]) => ({ kode, jumlah }));
  }, [terfilter]);

  // Sorotan globe (hover) mempersempit daftar tanpa mengubah filter.
  const fokus = hoverNegara ?? negaraAktif;
  const tampil = fokus
    ? terfilter.filter((b) => b.negara_kode === fokus)
    : terfilter;

  const detail = useMemo(
    () => terfilter.find((b) => b.id === beritaAktif) ?? null,
    [terfilter, beritaAktif],
  );

  const jumlahKerjaSama = terfilter.filter(
    (b) => b.bentuk !== "Pengembangan Domestik",
  ).length;

  return (
    <main className="flex flex-col gap-6">
      <FilterBar
        filters={filters}
        setFilters={setFilters}
        onReset={() => {
          setFilters(FILTER_AWAL);
          setNegaraAktif(null);
          setBeritaAktif(null);
        }}
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        {/* Globe */}
        <Card padded={false} className="overflow-hidden">
          <div className="flex flex-wrap items-start justify-between gap-4 p-5 pb-0">
            <SectionTitle
              title="Sebaran berita & jaringan kerja sama"
              hint="Arahkan kursor ke negara untuk menyorot; klik untuk mengunci fokus."
            />
            <div className="neu-in max-w-xs px-3.5 py-2">
              <p className="label-xs">Fokus</p>
              <p className="text-xs font-semibold">
                {fokus ? negaraByKode(fokus).nama : "Semua negara"}
              </p>
              {fokus && (
                <p className="mt-1 text-[10px] leading-snug text-[var(--ink-soft)]">
                  {negaraByKode(fokus).konteks}
                </p>
              )}
            </div>
          </div>

          <div className="h-[440px] w-full sm:h-[540px]">
            <GlobeView
              hitung={hitung}
              busur={busur}
              aktif={negaraAktif}
              dark={dark}
              onHover={setHoverNegara}
              onPilih={(k) => {
                setNegaraAktif(k);
                setBeritaAktif(null);
              }}
            />
          </div>

          <div className="grid grid-cols-2 gap-3 p-5 pt-0 sm:grid-cols-4">
            <Stat label="Total berita" value={terfilter.length} />
            <Stat
              label="Negara aktif"
              value={Object.keys(hitung).length}
              sub={`dari ${NEGARA.length} negara`}
            />
            <Stat
              label="Berita kerja sama"
              value={jumlahKerjaSama}
              sub="di luar pengembangan domestik"
            />
            <Stat
              label="Matra dipilih"
              value={filters.matra.length}
              sub="dari 5 matra"
            />
          </div>
        </Card>

        {/* Daftar berita */}
        <Card>
          <SectionTitle
            title="Daftar berita"
            hint={
              fokus
                ? `Disaring pada ${negaraByKode(fokus).nama}`
                : "Seluruh negara pada filter aktif"
            }
            right={
              <span className="neu-in rounded-full px-3 py-1 text-[11px] font-semibold tabular-nums">
                {tampil.length}
              </span>
            }
          />
          <NewsList
            data={tampil}
            terpilih={beritaAktif}
            onPilih={setBeritaAktif}
          />
        </Card>
      </div>

      {/* Ringkasan berita */}
      <Card>
        <SectionTitle
          title="Ringkasan berita"
          hint="Paragraf padu hasil ekstraksi 5W1H — rincian per unsur dapat dibuka di bawahnya."
        />
        <NewsDetail berita={detail} />
      </Card>

      {/* Chart pendukung */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <SectionTitle
            title="Timeline volume berita"
            hint="Agregasi per bulan pada rentang filter aktif."
          />
          <TimelineChart data={terfilter} />
        </Card>
        <Card>
          <SectionTitle title="Distribusi matra" hint="Jumlah berita per matra." />
          <MatraChart data={terfilter} />
        </Card>
      </div>

      <Card>
        <SectionTitle
          title="Volume per negara"
          hint="Klik batang untuk mengunci fokus negara pada globe."
        />
        <NegaraChart
          data={terfilter}
          onPilih={(kode) => {
            setNegaraAktif((k) => (k === kode ? null : kode));
            setBeritaAktif(null);
          }}
        />
      </Card>
    </main>
  );
}
