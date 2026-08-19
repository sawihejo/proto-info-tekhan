import type { Matra, Ringkasan } from "./types";
import { MATRA_LIST } from "./mock-data";

/**
 * SIMULASI pipeline AI di sisi frontend.
 *
 * Pada sistem sebenarnya, teks yang diinput admin dikirim ke backend FastAPI
 * lalu diproses Claude API dengan prompt terstruktur (ekstraksi 5W1H individual
 * → penyusunan ringkasan paragraf → klasifikasi matra). Modul ini hanya meniru
 * bentuk keluarannya agar alur UI dapat diuji tanpa backend.
 */

const KATA_KUNCI: Record<Matra, string[]> = {
  darat: [
    "tank",
    "howitzer",
    "artileri",
    "ranpur",
    "infanteri",
    "kavaleri",
    "meriam",
    "kendaraan taktis",
  ],
  laut: [
    "kapal",
    "fregat",
    "kapal selam",
    "korvet",
    "galangan",
    "maritim",
    "armada",
    "rudal antikapal",
  ],
  udara: [
    "jet",
    "pesawat",
    "skadron",
    "drone",
    "radar",
    "tempur",
    "lanud",
    "helikopter",
  ],
  siber: [
    "siber",
    "cyber",
    "jaringan",
    "perangkat lunak",
    "enkripsi",
    "insiden",
    "malware",
  ],
  "lintas-matra": ["satelit", "orbit", "roket", "peluncur", "antariksa", "wahana"],
};

/** Klasifikasi matra sederhana berbasis kecocokan kata kunci. */
export function klasifikasiMatra(teks: string): {
  matra: Matra;
  confidence: number;
} {
  const t = teks.toLowerCase();
  const skor = MATRA_LIST.map((m) => ({
    matra: m,
    n: KATA_KUNCI[m].reduce(
      (s, k) => s + (t.split(k).length - 1) * (k.includes(" ") ? 2 : 1),
      0,
    ),
  })).sort((a, b) => b.n - a.n);

  const total = skor.reduce((s, x) => s + x.n, 0);
  if (total === 0) return { matra: "darat", confidence: 0.4 };
  const conf = 0.55 + (skor[0].n / total) * 0.42;
  return { matra: skor[0].matra, confidence: Math.min(0.98, Number(conf.toFixed(2))) };
}

const kalimat = (teks: string) =>
  teks
    .replace(/\s+/g, " ")
    .split(/(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);

/** Tarik nama entitas kandidat: rangkaian kata berhuruf kapital / alfanumerik. */
export function ekstrakEntitas(teks: string): string[] {
  const cocok =
    teks.match(/\b[A-Z][A-Za-z]+(?:[- ][A-Z0-9][A-Za-z0-9]*)+\b/g) ?? [];
  const bersih = cocok
    .map((s) => s.trim())
    .filter((s) => s.length > 3 && s.split(" ").length <= 4);
  return [...new Set(bersih)].slice(0, 5);
}

export interface InputPipeline {
  judul: string;
  teks: string;
  negara_nama: string;
  tanggal: string;
}

/** Meniru latensi & bentuk keluaran pipeline AI. */
export async function prosesPipelineAI(
  input: InputPipeline,
): Promise<{ ringkasan: Ringkasan; matra: Matra; confidence: number; entitas: string[] }> {
  await new Promise((r) => setTimeout(r, 1200));

  const ks = kalimat(input.teks);
  const { matra, confidence } = klasifikasiMatra(
    `${input.judul} ${input.teks}`,
  );
  const entitas = ekstrakEntitas(`${input.judul}. ${input.teks}`);

  const tglPanjang = new Date(input.tanggal).toLocaleDateString("id-ID", {
    dateStyle: "long",
  });

  const paragraf =
    ks.length > 0
      ? [ks[0], ks[1], ks[2]].filter(Boolean).join(" ")
      : input.judul;

  return {
    matra,
    confidence,
    entitas,
    ringkasan: {
      what: ks[0] ?? input.judul,
      who:
        entitas.length > 0
          ? entitas.slice(0, 2).join(" dan ")
          : "Belum teridentifikasi dari teks yang diberikan.",
      when: tglPanjang,
      where: input.negara_nama,
      why: ks[2] ?? "Belum teridentifikasi dari teks yang diberikan.",
      how: ks[1] ?? "Belum teridentifikasi dari teks yang diberikan.",
      ringkasan_inti: paragraf,
      model_versi: "simulasi-frontend",
      dihasilkan_pada: new Date().toISOString(),
    },
  };
}
