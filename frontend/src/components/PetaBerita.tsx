"use client";

import { useEffect, useMemo, useState } from "react";
import FilterBar from "@/components/FilterBar";
import NewsList from "@/components/NewsList";
import NewsDetail from "@/components/NewsDetail";
import PetaDunia from "@/components/PetaDunia";
import {
  KategoriTambahanChart,
  MatraChart,
  NegaraChart,
  TimelineChart,
} from "@/components/ChartsLazy";
import { Card, SectionTitle, Stat } from "@/components/ui";
import {
  KATEGORI_TAMBAHAN_LIST,
  MATRA_LIST,
  META_DATA,
  NEGARA,
  negaraByKode,
} from "@/lib/mock-data";
import { BATAS_BERITA_PERIODE, ambilBeritaPeriode } from "@/lib/api-client";
import { useTema } from "@/lib/theme";
import type { Berita, Filters } from "@/lib/types";

/** Filter default: 2026 (brief v2 §2), dapat digeser ke 2025 lewat preset. */
const FILTER_AWAL: Filters = {
  dari: META_DATA.rentang_default.dari,
  sampai: META_DATA.rentang_default.sampai,
  matra: [...MATRA_LIST],
  kategoriTambahan: [...KATEGORI_TAMBAHAN_LIST],
  negara: NEGARA.map((n) => n.kode),
};

/**
 * Isi halaman /peta-berita, peta, filter, daftar berita, ringkasan, dan
 * chart pendukung. Dulu ini badan app/page.tsx; dipisah jadi komponen client
 * tersendiri saat rute dipecah dua (langkah 4, perombakan 1 September 2026)
 * karena Server Component pembungkusnya (app/peta-berita/page.tsx) yang kini
 * mengambil `berita` dari backend, bukan lagi lewat context useToko().
 */
export default function PetaBerita({
  beritaAwal,
  jumlahAwal,
  dariAwal,
  sampaiAwal,
}: {
  /** Berita untuk rentang [dariAwal, sampaiAwal], dimuat server. */
  beritaAwal: Berita[];
  /** Jumlah berita TERSIMPAN pada rentang awal (>= beritaAwal.length). */
  jumlahAwal: number;
  dariAwal: string;
  sampaiAwal: string;
}) {
  const { resolved } = useTema();
  const dark = resolved === "gelap";
  const [filters, setFilters] = useState<Filters>(FILTER_AWAL);
  const [hoverNegara, setHoverNegara] = useState<string | null>(null);
  const [negaraAktif, setNegaraAktif] = useState<string | null>(null);
  const [beritaAktif, setBeritaAktif] = useState<string | null>(null);

  // Filter tanggal dikirim ke backend: berita yang dimuat selalu milik satu
  // rentang (`dimuat`), dan filter lain (matra, negara, dst.) menyaring di
  // atasnya. Dulu semua disaring dari 300 berita terbaru, sehingga memilih
  // 2025 atau "Semua data" tidak bisa menjangkau berita lama.
  const [dimuat, setDimuat] = useState<{
    dari: string;
    sampai: string;
    berita: Berita[];
    jumlah: number;
  }>({ dari: dariAwal, sampai: sampaiAwal, berita: beritaAwal, jumlah: jumlahAwal });
  const [galatMuat, setGalatMuat] = useState<string | null>(null);

  const rentangSah =
    filters.dari !== "" && filters.sampai !== "" && filters.dari <= filters.sampai;
  const memuatRentang =
    rentangSah && (dimuat.dari !== filters.dari || dimuat.sampai !== filters.sampai);

  useEffect(() => {
    if (!rentangSah) return;
    if (dimuat.dari === filters.dari && dimuat.sampai === filters.sampai) return;
    let batal = false;

    const jalan = async () => {
      try {
        const data = await ambilBeritaPeriode(filters.dari, filters.sampai);
        if (batal) return;
        setGalatMuat(null);
        setDimuat({ dari: filters.dari, sampai: filters.sampai, ...data });
      } catch (e) {
        if (!batal) setGalatMuat(e instanceof Error ? e.message : String(e));
      }
    };

    void jalan();
    return () => {
      batal = true;
    };
  }, [rentangSah, filters.dari, filters.sampai, dimuat.dari, dimuat.sampai]);

  const berita = dimuat.berita;

  const terfilter = useMemo(
    () =>
      berita.filter(
        (b) =>
          b.tanggal_terbit >= filters.dari &&
          b.tanggal_terbit <= filters.sampai &&
          // matra dan kategori_tambahan SALING EKSKLUSIF (tepat satu terisi
          // per berita), cocok kalau matra-nya ada di filter Matra, ATAU
          // kategori_tambahan-nya ada di filter Kategori Tambahan.
          ((b.matra !== null && filters.matra.includes(b.matra)) ||
            (b.kategori_tambahan !== null &&
              filters.kategoriTambahan.includes(b.kategori_tambahan))) &&
          filters.negara.includes(b.negara_kode),
      ),
    [berita, filters],
  );

  const hitung = useMemo(() => {
    const h: Record<string, number> = {};
    for (const b of terfilter) h[b.negara_kode] = (h[b.negara_kode] ?? 0) + 1;
    return h;
  }, [terfilter]);

  // Busur peta: relasi kerja sama Indonesia ↔ negara mitra pada data terfilter.
  const busur = useMemo(() => {
    const m: Record<string, number> = {};
    for (const b of terfilter) {
      if (b.negara_kode !== "IDN" && b.negara_terlibat.includes("IDN"))
        m[b.negara_kode] = (m[b.negara_kode] ?? 0) + 1;
    }
    return Object.entries(m).map(([kode, jumlah]) => ({ kode, jumlah }));
  }, [terfilter]);

  // Sorotan peta (hover) mempersempit daftar tanpa mengubah filter.
  const fokus = hoverNegara ?? negaraAktif;

  // useMemo (E5, perombakan 1 September 2026): dulu lintasan penuh array
  // ini berjalan di BADAN render, bukan di dalam memo, berarti setiap
  // event hover-in/hover-out di peta (yang bisa terpicu berkali-kali per
  // detik saat kursor menyapu banyak negara) memicu .filter() penuh atas
  // terfilter (bisa sampai 300 baris), lalu me-render ulang seluruh
  // <NewsList> yang menampilkannya. Dibungkus useMemo supaya hanya
  // terhitung ulang saat terfilter atau fokus benar-benar berubah.
  const tampil = useMemo(
    () => (fokus ? terfilter.filter((b) => b.negara_kode === fokus) : terfilter),
    [terfilter, fokus],
  );

  const detail = useMemo(
    () => terfilter.find((b) => b.id === beritaAktif) ?? null,
    [terfilter, beritaAktif],
  );

  // useMemo (E6): sama alasannya dengan `tampil`, lintasan .filter() penuh
  // yang sebelumnya ikut berjalan ulang pada setiap event hover walau
  // nilainya hanya bergantung pada `terfilter`.
  const jumlahKerjaSama = useMemo(
    () => terfilter.filter((b) => b.bentuk !== "pengembangan-domestik").length,
    [terfilter],
  );

  return (
    <>
      <FilterBar
        filters={filters}
        setFilters={setFilters}
        onReset={() => {
          setFilters(FILTER_AWAL);
          setNegaraAktif(null);
          setBeritaAktif(null);
        }}
      />

      {/* Kejujuran angka: selalu sandingkan yang dimuat dengan yang tersimpan
          pada rentang tanggal terpilih, supaya batas muat tidak terbaca
          sebagai batas data. */}
      <p
        role="status"
        className="px-1 text-[15px] leading-relaxed text-[var(--ink-faint)]"
      >
        {galatMuat
          ? `Berita untuk rentang ini gagal dimuat (${galatMuat}). Ubah rentang tanggal untuk mencoba lagi.`
          : !rentangSah
            ? "Rentang tanggal belum sah: tanggal awal harus sebelum tanggal akhir."
            : memuatRentang
              ? "Memuat berita untuk rentang tanggal ini…"
              : dimuat.jumlah > dimuat.berita.length
                ? `Rentang ini menyimpan ${dimuat.jumlah} berita relevan, tetapi hanya ${dimuat.berita.length} terbaru yang dimuat (batas ${BATAS_BERITA_PERIODE} per permintaan). Persempit rentang tanggal untuk menjangkau sisanya.`
                : `Seluruh ${dimuat.jumlah} berita relevan yang tersimpan pada rentang ini dimuat; ${terfilter.length} lolos filter matra, kategori, dan negara.`}
      </p>

      <div className="grid gap-4 sm:gap-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        {/* Peta */}
        <Card padded={false} className="overflow-hidden">
          <div className="flex flex-wrap items-start justify-between gap-4 p-4 pb-0 sm:p-5 sm:pb-0">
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
                <p className="mt-1 text-[15px] leading-snug text-[var(--ink-soft)]">
                  {negaraByKode(fokus).konteks}
                </p>
              )}
            </div>
          </div>

          <div className="h-[320px] w-full sm:h-[440px] md:h-[540px]">
            <PetaDunia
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
              sub="dari 3 matra"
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
              <span className="neu-in rounded-full px-3 py-1 text-[15px] font-semibold tabular-nums">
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
          hint="Paragraf padu hasil ekstraksi 5W1H. Rincian per unsur dapat dibuka di bawahnya."
        />
        <NewsDetail berita={detail} />
      </Card>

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
          title="Distribusi kategori tambahan"
          hint="Siber/lintas-matra/kebijakan-umum, bukan matra, dihitung terpisah."
        />
        <KategoriTambahanChart data={terfilter} />
      </Card>

      <Card>
        <SectionTitle
          title="Volume per negara"
          hint="Klik batang untuk mengunci fokus negara pada peta."
        />
        <NegaraChart
          data={terfilter}
          onPilih={(kode) => {
            setNegaraAktif((k) => (k === kode ? null : kode));
            setBeritaAktif(null);
          }}
        />
      </Card>
    </>
  );
}
