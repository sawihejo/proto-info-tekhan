"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Globe, { type GlobeMethods } from "react-globe.gl";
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

export default function GlobeView({
  hitung,
  busur,
  aktif,
  onHover,
  onPilih,
  dark,
}: Props) {
  const globeRef = useRef<GlobeMethods | undefined>(undefined);
  const wrapRef = useRef<HTMLDivElement>(null);
  const [features, setFeatures] = useState<CountryFeature[]>([]);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const [hover, setHover] = useState<string | null>(null);

  // Muat batas negara (world-atlas disalin ke /public → tanpa request eksternal)
  useEffect(() => {
    let batal = false;
    fetch("/countries-110m.json")
      .then((r) => r.json())
      .then((topo) => {
        if (batal) return;
        const fc = topojson.feature(
          topo,
          topo.objects.countries,
        ) as unknown as FeatureCollection;
        setFeatures(fc.features as CountryFeature[]);
      })
      .catch(() => setFeatures([]));
    return () => {
      batal = true;
    };
  }, []);

  // Ukuran responsif mengikuti kontainer
  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const ukur = () => {
      const r = el.getBoundingClientRect();
      setSize((s) =>
        s.w === r.width && s.h === r.height ? s : { w: r.width, h: r.height },
      );
    };
    ukur();
    const ro = new ResizeObserver(ukur);
    ro.observe(el);
    window.addEventListener("resize", ukur);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", ukur);
    };
  }, []);

  // Rotasi otomatis, berhenti saat ada interaksi
  useEffect(() => {
    const g = globeRef.current;
    if (!g) return;
    const c = g.controls();
    c.autoRotate = !hover && !aktif;
    c.autoRotateSpeed = 0.3;
    c.enableZoom = true;
  }, [hover, aktif, size.w]);

  // Kamera: fokus ke negara terpilih, kembali ke Indonesia saat dilepas
  useEffect(() => {
    const g = globeRef.current;
    if (!g) return;
    const n = aktif ? negaraByKode(aktif) : IDN;
    g.pointOfView({ lat: n.lat, lng: n.lng, altitude: aktif ? 1.7 : 2.4 }, 900);
  }, [aktif]);

  const maks = Math.max(1, ...Object.values(hitung));

  const warna = useMemo(() => {
    const netral = dark ? "255, 255, 255" : "43, 52, 64";
    return (f: object) => {
      const kode = idToKode[String((f as CountryFeature).id ?? "")];
      const n = kode ? (hitung[kode] ?? 0) : 0;
      if (!kode || n === 0) return `rgba(${netral}, ${dark ? 0.07 : 0.06})`;
      const t = n / maks; // 0..1 → intensitas heatmap
      const alpha = 0.3 + t * 0.6;
      if (kode === (hover ?? aktif))
        return `rgba(63, 208, 192, ${Math.min(1, alpha + 0.28)})`;
      // Indonesia dibedakan warnanya sebagai poros analisis
      if (kode === "IDN") return `rgba(226, 148, 61, ${alpha})`;
      return `rgba(15, 143, 134, ${alpha})`;
    };
  }, [hitung, maks, hover, aktif, dark]);

  const titik = useMemo(
    () =>
      NEGARA.filter((n) => (hitung[n.kode] ?? 0) > 0).map((n) => ({
        ...n,
        jumlah: hitung[n.kode] ?? 0,
      })),
    [hitung],
  );

  const busurData = useMemo(
    () =>
      busur.map((b) => {
        const n = negaraByKode(b.kode);
        return {
          startLat: IDN.lat,
          startLng: IDN.lng,
          endLat: n.lat,
          endLng: n.lng,
          jumlah: b.jumlah,
          kode: b.kode,
          nama: n.nama,
        };
      }),
    [busur],
  );

  const maksBusur = Math.max(1, ...busur.map((b) => b.jumlah));

  return (
    <div ref={wrapRef} className="relative h-full w-full">
      {size.w > 0 && (
        <Globe
          ref={globeRef as React.MutableRefObject<GlobeMethods | undefined>}
          width={size.w}
          height={size.h}
          backgroundColor="rgba(0,0,0,0)"
          showAtmosphere
          atmosphereColor={dark ? "#3fd0c0" : "#8fb6c9"}
          atmosphereAltitude={0.16}
          globeMaterial={
            {
              color: dark ? "#2b323c" : "#dfe4ec",
              transparent: false,
            } as never
          }
          showGraticules
          polygonsData={features}
          polygonAltitude={(f) =>
            idToKode[String((f as CountryFeature).id ?? "")] === (hover ?? aktif)
              ? 0.05
              : 0.008
          }
          polygonCapColor={warna}
          polygonSideColor={() => "rgba(15, 143, 134, 0.22)"}
          polygonStrokeColor={() =>
            dark ? "rgba(255,255,255,0.18)" : "rgba(43,52,64,0.22)"
          }
          polygonsTransitionDuration={300}
          onPolygonHover={(f) => {
            const kode = f
              ? idToKode[String((f as CountryFeature).id ?? "")]
              : null;
            setHover(kode ?? null);
            onHover(kode ?? null);
          }}
          onPolygonClick={(f) => {
            const kode = idToKode[String((f as CountryFeature).id ?? "")];
            onPilih(kode && kode !== aktif ? kode : null);
          }}
          arcsData={busurData}
          arcColor={(d: object) => {
            const a = d as { kode: string };
            return a.kode === (hover ?? aktif)
              ? ["rgba(63,208,192,0.95)", "rgba(226,148,61,0.95)"]
              : ["rgba(15,143,134,0.45)", "rgba(226,148,61,0.35)"];
          }}
          arcStroke={(d) =>
            0.22 + ((d as { jumlah: number }).jumlah / maksBusur) * 0.55
          }
          arcAltitudeAutoScale={0.42}
          arcDashLength={0.45}
          arcDashGap={0.9}
          arcDashAnimateTime={3200}
          arcsTransitionDuration={500}
          pointsData={titik}
          pointLat="lat"
          pointLng="lng"
          pointColor={(d) =>
            (d as { kode: string }).kode === "IDN" ? "#e2943d" : "#3fd0c0"
          }
          pointAltitude={(d) =>
            0.03 + ((d as { jumlah: number }).jumlah / maks) * 0.2
          }
          pointRadius={0.4}
          pointsTransitionDuration={400}
        />
      )}

      {/* Legenda */}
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
          <span className="flex items-center gap-1.5 text-[10px] font-medium text-[var(--ink-soft)]">
            <span className="h-2 w-2 rounded-full bg-[#e2943d]" /> Indonesia
          </span>
          <span className="flex items-center gap-1.5 text-[10px] font-medium text-[var(--ink-soft)]">
            <span className="h-0.5 w-4 rounded-full bg-[#0f8f86]" /> Kerja sama
          </span>
        </div>
      </div>
    </div>
  );
}
