"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useSyncExternalStore,
  type ReactNode,
} from "react";

export type Tema = "sistem" | "terang" | "gelap";
type TemaResolved = "terang" | "gelap";

const KUNCI_TEMA = "dashboard.tema";
/** Event kustom — supaya perubahan tema di tab yang sama ikut memicu
 * useSyncExternalStore juga ("storage" bawaan browser hanya menyala di
 * tab LAIN, bukan tab yang memanggil localStorage.setItem sendiri). */
const EVENT_TEMA_BERUBAH = "dashboard.tema-berubah";

interface TokoTema {
  tema: Tema;
  resolved: TemaResolved;
  setTema: (t: Tema) => void;
}

const Ctx = createContext<TokoTema | null>(null);

function bacaTemaTersimpan(): Tema {
  try {
    const v = localStorage.getItem(KUNCI_TEMA);
    if (v === "terang" || v === "gelap" || v === "sistem") return v;
  } catch {
    /* localStorage tidak tersedia (mode privat dsb.) */
  }
  return "sistem";
}

function bacaSistemResolved(): TemaResolved {
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "gelap"
    : "terang";
}

/** Terapkan atribut data-theme ke <html>. "sistem" -> hapus atribut, biarkan
 * CSS @media prefers-color-scheme yang menentukan (lihat globals.css). */
function terapkan(tema: Tema) {
  const root = document.documentElement;
  if (tema === "sistem") {
    root.removeAttribute("data-theme");
  } else {
    root.setAttribute("data-theme", tema === "gelap" ? "dark" : "light");
  }
}

// --- Sinkronisasi via useSyncExternalStore ---------------------------------
// Dipilih ketimbang pola useState+useEffect biasa karena membaca localStorage
// murni "baca state dari luar React ke dalam React", dan useSyncExternalStore
// adalah primitif yang memang dirancang untuk itu — tanpa perlu memanggil
// setState di badan efek (yang dianggap anti-pola oleh linter), dan otomatis
// aman dari hydration mismatch.

let cache: { tema: Tema; resolved: TemaResolved } | null = null;

function getSnapshot() {
  const tema = bacaTemaTersimpan();
  const resolved = tema === "sistem" ? bacaSistemResolved() : tema;
  if (!cache || cache.tema !== tema || cache.resolved !== resolved) {
    cache = { tema, resolved };
  }
  return cache;
}

// Objek tetap di level modul — HARUS referensi stabil antar-panggilan,
// beda dari getSnapshot() yang boleh berubah saat localStorage berubah.
// Nilai baru tiap render bikin useSyncExternalStore mengira snapshot selalu
// berbeda dan berulang render tanpa henti ("getServerSnapshot should be
// cached" — ditemukan lewat log dev server saat verifikasi visual).
const SNAPSHOT_SERVER: { tema: Tema; resolved: TemaResolved } = {
  tema: "sistem",
  resolved: "terang",
};

function getServerSnapshot() {
  return SNAPSHOT_SERVER;
}

function subscribe(callback: () => void) {
  const mq = window.matchMedia("(prefers-color-scheme: dark)");
  window.addEventListener("storage", callback);
  window.addEventListener(EVENT_TEMA_BERUBAH, callback);
  mq.addEventListener("change", callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(EVENT_TEMA_BERUBAH, callback);
    mq.removeEventListener("change", callback);
  };
}

export function PenyediaTema({ children }: { children: ReactNode }) {
  const { tema, resolved } = useSyncExternalStore(
    subscribe,
    getSnapshot,
    getServerSnapshot,
  );

  const setTema = useCallback((t: Tema) => {
    try {
      localStorage.setItem(KUNCI_TEMA, t);
    } catch {
      /* abaikan */
    }
    window.dispatchEvent(new Event(EVENT_TEMA_BERUBAH));
  }, []);

  // Satu-satunya efek yang tersisa: menyalin state React -> atribut DOM.
  // Ini arah yang benar untuk useEffect (sinkronkan sistem eksternal dari
  // React), bukan sebaliknya, jadi tidak kena aturan set-state-in-effect.
  useEffect(() => {
    terapkan(tema);
  }, [tema]);

  return (
    <Ctx.Provider value={{ tema, resolved, setTema }}>{children}</Ctx.Provider>
  );
}

export function useTema() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useTema harus dipakai di dalam <PenyediaTema>");
  return c;
}

/** Dijalankan sebagai skrip inline di <head> — sinkron, sebelum React
 * hydrate, supaya tidak ada kedipan tema salah saat halaman dimuat. */
export const SKRIP_ANTI_FLASH = `
(function() {
  try {
    var t = localStorage.getItem("${KUNCI_TEMA}");
    if (t === "terang") document.documentElement.setAttribute("data-theme", "light");
    else if (t === "gelap") document.documentElement.setAttribute("data-theme", "dark");
  } catch (e) {}
})();
`;
