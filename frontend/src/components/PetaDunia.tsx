"use client";

import { useEffect, useMemo, useState } from "react";
import { geoEqualEarth, geoPath } from "d3-geo";
import * as topojson from "topojson-client";
import type { Feature, FeatureCollection } from "geojson";
import { NEGARA, negaraByKode } from "@/lib/mock-data";

type CountryFeature = Feature & { id?: string | number };

export interface BusurKerjaSama {
  /** kode negara mitra (pasangan selalu Indonesia ↔ mitra) */
  kode: string;
  jumlah: number;
}

interface Props {
  /** jumlah berita per kode ISO-3 setelah filter */
  hitung: Record<string, number>;
  /** relasi kerja sama Indonesia ↔ negara mitra pada data terfilter */
  busur: BusurKerjaSama[];
  aktif: string | null;
  onHover: (kode: string | null) => void;
  onPilih: (kode: string | null) => void;
  dark: boolean;
}

const idToKode: Record<string, string> = Object.fromEntries(
  NEGARA.map((n) => [n.id, n.kode]),
);

const IDN = NEGARA[0];

const LEBAR = 960;
const TINGGI = 480;

// fitExtent atas Sphere: Equal Earth terbesar yang muat 960x480 dengan
// margin 8. Aritmetika murni, aman dijalankan saat SSR (tidak menyentuh
// window/DOM), beda dengan react-globe.gl yang butuh WebGL sejak modul
// dievaluasi.
//
// Peta ini berpusat di 0 derajat bujur, bukan dirotasi ke Indonesia.
// Konsekuensinya: pada antimeridian yang jatuh di Pasifik, busur Indonesia
// (118 BT) ke Amerika Serikat (98,6 BB) digambar ke arah BARAT melewati
// Eropa dan Atlantik, bukan ke timur lewat Pasifik seperti lingkaran besar
// di globe 3D lama. Sembilan mitra lain (2,4 BT - 133,8 BT) tidak terdampak.
// Diterima apa adanya (rapat 1 September 2026): me-rotate([-150,0]) untuk
// memusatkan Indonesia justru memindahkan potongan peta ke 30 BT, membelah
// Turki dan Rusia menjadi dua bagian di tepi kiri-kanan.
const proyeksi = geoEqualEarth().fitExtent(
  [
    [8, 8],
    [LEBAR - 8, TINGGI - 8],
  ],
  { type: "Sphere" },
);
const jalur = geoPath(proyeksi);
const SFERA = jalur({ type: "Sphere" }) ?? "";

interface BentukNegara {
  kode: string | null;
  nama: string | null;
  d: string;
}

/** Warna choropleth, disalin PERSIS dari GlobeView.tsx (globe 3D lama) supaya
 * heatmap-nya tetap sama walau rendernya kini SVG, bukan WebGL. */
function warnaNegara(
  kode: string | null,
  hitung: Record<string, number>,
  maks: number,
  fokus: string | null,
  dark: boolean,
): string {
  const netral = dark ? "255, 255, 255" : "43, 52, 64";
  const n = kode ? (hitung[kode] ?? 0) : 0;
  // Kejanggalan yang dipertahankan dari globe lama: negara berfokus dengan
  // n === 0 tetap dapat warna netral, bukan teal sorotan, karena cabang ini
  // menyala lebih dulu. Perilaku sekarang, bukan bug baru di peta ini.
  if (!kode || n === 0) return `rgba(${netral}, ${dark ? 0.07 : 0.06})`;
  const t = n / maks; // 0..1 -> intensitas heatmap
  const alpha = 0.3 + t * 0.6;
  if (kode === fokus) return `rgba(63, 208, 192, ${Math.min(1, alpha + 0.28)})`;
  // Indonesia dibedakan warnanya sebagai poros analisis
  if (kode === "IDN") return `rgba(226, 148, 61, ${alpha})`;
  return `rgba(15, 143, 134, ${alpha})`;
}

export default function PetaDunia({
  hitung,
  busur,
  aktif,
  onHover,
  onPilih,
  dark,
}: Props) {
  const [bentuk, setBentuk] = useState<BentukNegara[]>([]);
  const [hover, setHover] = useState<string | null>(null);

  // Muat batas negara (world-atlas disalin ke /public, tanpa request
  // eksternal). geoPath dijalankan SEKALI di sini untuk seluruh 177 fitur;
  // render berikutnya hanya mengubah atribut fill pada path yang sudah jadi,
  // bukan menghitung ulang geometrinya.
  useEffect(() => {
    let batal = false;
    fetch("/countries-110m.json", { cache: "force-cache" })
      .then((r) => r.json())
      .then((topo) => {
        if (batal) return;
        const fc = topojson.feature(
          topo,
          topo.objects.countries,
        ) as unknown as FeatureCollection;
        const hasil: BentukNegara[] = [];
        for (const f of fc.features) {
          const d = jalur(f as CountryFeature);
          if (!d) continue; // geometri kosong, lewati
          const kode =
            idToKode[String((f as CountryFeature).id ?? "")] ?? null;
          hasil.push({ kode, nama: kode ? negaraByKode(kode).nama : null, d });
        }
        setBentuk(hasil);
      })
      .catch(() => setBentuk([]));
    return () => {
      batal = true;
    };
  }, []);

  const fokus = hover ?? aktif;
  const maks = Math.max(1, ...Object.values(hitung));

  const titik = useMemo(
    () => NEGARA.filter((n) => (hitung[n.kode] ?? 0) > 0),
    [hitung],
  );

  // Titik diproyeksikan + kurva bezier kuadratik. proyeksi() murni fungsi
  // matematika (bukan state React), aman dipanggil langsung di useMemo.
  const busurJalur = useMemo(() => {
    const a = proyeksi([IDN.lng, IDN.lat]);
    if (!a) return [];
    const maksBusur = Math.max(1, ...busur.map((x) => x.jumlah));
    const hasil: { kode: string; d: string; tebal: number }[] = [];
    for (const b of busur) {
      const n = negaraByKode(b.kode);
      const p = proyeksi([n.lng, n.lat]);
      if (!p) continue;
      const [x0, y0] = a;
      const [x1, y1] = p;
      const dx = x1 - x0;
      const dy = y1 - y0;
      const panjang = Math.hypot(dx, dy);
      if (panjang < 1) continue; // negara berimpit, tak ada busur

      // Normal tegak lurus tali busur, dinormalkan. Tandanya DIPAKSA
      // mengarah ke atas layar (ny < 0) supaya semua busur melengkung ke
      // arah yang sama, apa pun urutan titik ujungnya. Tanpa pemaksaan ini,
      // mitra di sebelah barat Indonesia melengkung ke bawah dan mitra di
      // timur ke atas, dan peta terbaca seperti dua kelompok relasi yang
      // berbeda jenis.
      let nx = -dy / panjang;
      let ny = dx / panjang;
      if (ny > 0) {
        nx = -nx;
        ny = -ny;
      }
      // 0,18 dipilih setelah dicoba: 0,10 nyaris lurus dan bertumpuk dengan
      // garis pantai, 0,30 melengkung sampai keluar bingkai untuk pasangan
      // terjauh (Indonesia-Amerika Serikat).
      const tonjol = panjang * 0.18;
      const cx = (x0 + x1) / 2 + nx * tonjol;
      const cy = (y0 + y1) / 2 + ny * tonjol;
      hasil.push({
        kode: b.kode,
        d: `M ${x0.toFixed(1)} ${y0.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x1.toFixed(1)} ${y1.toFixed(1)}`,
        tebal: 1 + (b.jumlah / maksBusur) * 2.5,
      });
    }
    return hasil;
  }, [busur]);

  return (
    <div className="relative h-full w-full">
      <svg
        viewBox={`0 0 ${LEBAR} ${TINGGI}`}
        preserveAspectRatio="xMidYMid meet"
        className="h-full w-full"
        role="img"
        aria-label="Peta sebaran berita per negara"
        onPointerLeave={() => {
          setHover(null);
          onHover(null);
        }}
      >
        {/* 1. Sfera/laut, nilai persis globeMaterial.color globe lama */}
        <path d={SFERA} fill={dark ? "#2b323c" : "#dfe4ec"} stroke="none" />

        {/* 2. Negara */}
        <g>
          {bentuk.map((b, i) => (
            <path
              key={i}
              d={b.d}
              fill={warnaNegara(b.kode, hitung, maks, fokus, dark)}
              stroke={dark ? "rgba(255,255,255,0.18)" : "rgba(43,52,64,0.22)"}
              strokeWidth={b.kode && b.kode === fokus ? 1.6 : 0.5}
              vectorEffect="non-scaling-stroke"
              style={{ transition: "fill 300ms ease" }}
              className={b.kode ? "cursor-pointer" : undefined}
              onPointerEnter={() => {
                setHover(b.kode);
                onHover(b.kode);
              }}
              onClick={() => {
                if (b.kode) onPilih(b.kode !== aktif ? b.kode : null);
              }}
            >
              {b.kode && (
                <title>{`${b.nama} - ${hitung[b.kode] ?? 0} berita`}</title>
              )}
            </path>
          ))}
        </g>

        {/* 3. Busur kerja sama Indonesia - mitra */}
        <g pointerEvents="none">
          {busurJalur.map((b) => (
            <path
              key={b.kode}
              d={b.d}
              fill="none"
              stroke={
                b.kode === fokus ? "rgba(63,208,192,0.9)" : "rgba(15,143,134,0.55)"
              }
              strokeWidth={b.tebal}
              strokeLinecap="round"
              className="busur-alir"
            />
          ))}
        </g>

        {/* 4. Titik negara */}
        <g pointerEvents="none">
          {titik.map((n) => {
            const p = proyeksi([n.lng, n.lat]);
            if (!p) return null;
            const jumlah = hitung[n.kode] ?? 0;
            const r = 2.4 + (jumlah / maks) * 3.2;
            // toFixed, bukan angka mentah: proyeksi() bisa mengembalikan
            // desimal berbeda di digit terakhir antara render server dan
            // klien (perbedaan floating-point mesin JS), dan React menandai
            // itu sebagai hydration mismatch walau tidak terlihat sama
            // sekali secara visual. Path busur di bawah sudah aman karena
            // memakai toFixed(1) di string d-nya; lingkaran ini menyusul
            // pola yang sama.
            return (
              <circle
                key={n.kode}
                cx={p[0].toFixed(2)}
                cy={p[1].toFixed(2)}
                r={r.toFixed(2)}
                fill={n.kode === "IDN" ? "#e2943d" : "#3fd0c0"}
                stroke={dark ? "#1c2027" : "#e8ecf2"}
                strokeWidth={1}
              />
            );
          })}
        </g>
      </svg>

      {/* Legenda, apa adanya dari globe lama */}
      <div className="pointer-events-none absolute bottom-4 left-4 flex flex-col gap-2">
        <div className="neu-flat flex items-center gap-3 rounded-full px-4 py-2">
          <span className="label-xs">Sedikit</span>
          <span
            className="h-2 w-20 rounded-full"
            style={{
              background:
                "linear-gradient(90deg, rgba(15,143,134,0.3), rgba(15,143,134,1))",
            }}
          />
          <span className="label-xs">Banyak</span>
        </div>
        <div className="neu-flat flex items-center gap-3 rounded-full px-4 py-2">
          <span className="flex items-center gap-1.5 text-[15px] font-medium text-[var(--ink-soft)]">
            <span className="h-2 w-2 rounded-full bg-[#e2943d]" /> Indonesia
          </span>
          <span className="flex items-center gap-1.5 text-[15px] font-medium text-[var(--ink-soft)]">
            <span className="h-0.5 w-4 rounded-full bg-[#0f8f86]" /> Kerja sama
          </span>
        </div>
      </div>
    </div>
  );
}
