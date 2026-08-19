"use client";

import dynamic from "next/dynamic";
import { useMemo, useState } from "react";
import FilterBar from "@/components/FilterBar";
import NewsList from "@/components/NewsList";
import NewsDetail from "@/components/NewsDetail";
import SheetRingkasan from "@/components/SheetRingkasan";
import { MatraChart, NegaraChart, TimelineChart } from "@/components/Charts";
import { Card, SectionTitle, Stat } from "@/components/ui";
import { MATRA_LIST, META_DATA, NEGARA, negaraByKode } from "@/lib/mock-data";
import { useToko } from "@/lib/store";
import { useTema } from "@/lib/theme";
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
  const { resolved } = useTema();
  const dark = resolved === "gelap";
  const [filters, setFilters] = useState<Filters>(FILTER_AWAL);
  const [hoverNegara, setHoverNegara] = useState<string | null>(null);
  const [negaraAktif, setNegaraAktif] = useState<string | null>(null);
  const [beritaAktif, setBeritaAktif] = useState<string | null>(null);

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

  // Dua konsep yang SENGAJA dipisah — dulu keduanya satu, dan itu sumber
  // masalah:
  //
  // `sorot`  : negara yang ditunjuk kursor. Hanya memengaruhi tampilan globe
  //            dan kartu "Fokus". Murah, boleh berubah tiap gerakan mouse.
  // `fokus`  : negara yang DIKUNCI lewat klik. Inilah yang menyaring daftar.
  //
  // Sebelumnya hover ikut menyaring daftar, sehingga satu gerakan mouse
  // memicu penyaringan ulang + render ulang NewsList, chart, dan Stat.
  // Melintasi Eropa berarti puluhan siklus itu beruntun — itu yang membuat
  // hover terasa kaku, bukan durasi animasi globe-nya. Sekaligus lebih masuk
  // akal sebagai antarmuka: daftar yang berubah-ubah mengikuti mouse
  // menyulitkan pengguna membaca apa pun.
  const sorot = hoverNegara ?? negaraAktif;
  const fokus = negaraAktif;
  const tampil = fokus
    ? terfilter.filter((b) => b.negara_kode === fokus)
    : terfilter;

  const detail = useMemo(
    () => terfilter.find((b) => b.id === beritaAktif) ?? null,
    [terfilter, beritaAktif],
  );

  const jumlahKerjaSama = terfilter.filter(
    (b) => b.bentuk !== "pengembangan-domestik",
  ).length;

  return (
    <main className="flex flex-col gap-4 sm:gap-6">
      <FilterBar
        filters={filters}
        setFilters={setFilters}
        onReset={() => {
          setFilters(FILTER_AWAL);
          setNegaraAktif(null);
          setBeritaAktif(null);
        }}
      />

      {/* Globe melebar penuh: peta adalah pusat orientasi, dan lebar penuh
          memberi ruang gerak rotasi yang jauh lebih enak dipakai. */}
      <Card padded={false} className="overflow-hidden">
          <div className="flex flex-wrap items-start justify-between gap-4 p-4 pb-0 sm:p-5 sm:pb-0">
            <SectionTitle
              title="Sebaran berita & jaringan kerja sama"
              hint="Arahkan kursor ke negara untuk menyorot; klik untuk mengunci fokus."
            />
            <div className="neu-in max-w-xs px-3.5 py-2">
              <p className="label-xs">Fokus</p>
              <p className="text-xs font-semibold">
                {sorot ? negaraByKode(sorot).nama : "Semua negara"}
              </p>
              {sorot && (
                <p className="mt-1 text-[10px] leading-snug text-[var(--ink-soft)]">
                  {negaraByKode(sorot).konteks}
                </p>
              )}
              <p className="mt-1 text-[10px] text-[var(--ink-faint)]">
                {fokus ? "terkunci — klik lagi untuk lepas" : "klik untuk mengunci"}
              </p>
            </div>
          </div>

          <div className="h-[320px] w-full sm:h-[440px] md:h-[540px]">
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

          <div className="grid grid-cols-2 gap-2.5 p-4 pt-0 sm:grid-cols-4 sm:gap-3 sm:p-5 sm:pt-0">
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

      {/* Master-detail: daftar di kiri, ringkasan di kanan. Ditaruh
          berdampingan supaya memilih berita lain tidak perlu menggulir —
          sebelumnya ringkasan berada di baris terpisah di bawah, sehingga
          alurnya jadi klik -> gulir turun -> gulir naik lagi. */}
      <div className="grid gap-4 sm:gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)]">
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

        {/* Di layar kecil kolom berdampingan tidak muat, jadi ringkasan
            tampil sebagai sheet dari bawah (lihat SheetRingkasan). */}
        {/* SENGAJA tanpa sticky dan tanpa scroll internal.
            Percobaan sebelumnya membuat kartu ini sticky setinggi layar dengan
            overflow sendiri. Akibatnya separuh kanan layar menjadi perangkap
            gulir: roda mouse menggulir isi kartu, dan halaman baru bergerak
            setelah isi kartu habis — pengguna merasa layarnya terkunci dan
            tidak bisa mencapai grafik di bawah.
            Sekarang kartu mengalir biasa dan seluruh halaman bergulir sebagai
            satu kesatuan. Konsekuensinya ringkasan tidak lagi ikut terlihat
            saat menggulir jauh ke bawah — itu harga yang sepadan untuk gulir
            yang bisa ditebak. */}
        <Card className="hidden lg:block">
          <SectionTitle
            title="Ringkasan berita"
            hint="Paragraf padu hasil ekstraksi 5W1H — rincian per unsur dapat dibuka di bawahnya."
          />
          <NewsDetail berita={detail} />
        </Card>
      </div>

      {/* Chart pendukung */}
      <div className="grid gap-4 sm:gap-6 lg:grid-cols-3">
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
      {/* Hanya tampil di bawah lg; di layar lebar ringkasan sudah
          berdampingan dengan daftar. */}
      <SheetRingkasan berita={detail} onTutup={() => setBeritaAktif(null)} />
    </main>
  );
}
