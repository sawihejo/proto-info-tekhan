"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { BERITA } from "./mock-data";
import type { Berita, SesiAdmin } from "./types";

const KUNCI_BERITA = "dashboard.berita_admin";
const KUNCI_SESI = "dashboard.sesi_admin";

/**
 * Kredensial demo prototipe. Pada sistem sebenarnya, verifikasi dilakukan di
 * backend FastAPI (bcrypt + JWT) — bukan di sisi klien seperti ini.
 */
export const KREDENSIAL_DEMO = { username: "admin", password: "pussiber2026" };

interface Toko {
  /** data contoh + berita hasil input admin */
  berita: Berita[];
  beritaAdmin: Berita[];
  tambahBerita: (b: Berita) => void;
  perbaruiBerita: (id: string, patch: Partial<Berita>) => void;
  hapusBerita: (id: string) => void;
  sesi: SesiAdmin | null;
  login: (username: string, password: string) => { ok: boolean; pesan?: string };
  logout: () => void;
  /** true setelah localStorage terbaca — cegah flicker/hydration mismatch */
  siap: boolean;
}

const Ctx = createContext<Toko | null>(null);

export function PenyediaData({ children }: { children: ReactNode }) {
  const [beritaAdmin, setBeritaAdmin] = useState<Berita[]>([]);
  const [sesi, setSesi] = useState<SesiAdmin | null>(null);
  const [siap, setSiap] = useState(false);

  useEffect(() => {
    try {
      const b = localStorage.getItem(KUNCI_BERITA);
      if (b) setBeritaAdmin(JSON.parse(b) as Berita[]);
      const s = localStorage.getItem(KUNCI_SESI);
      if (s) setSesi(JSON.parse(s) as SesiAdmin);
    } catch {
      /* abaikan data lama yang tidak terbaca */
    }
    setSiap(true);
  }, []);

  const simpan = useCallback((next: Berita[]) => {
    setBeritaAdmin(next);
    try {
      localStorage.setItem(KUNCI_BERITA, JSON.stringify(next));
    } catch {
      /* penyimpanan penuh / mode privat */
    }
  }, []);

  const tambahBerita = useCallback(
    (b: Berita) => simpan([b, ...beritaAdmin]),
    [beritaAdmin, simpan],
  );

  const perbaruiBerita = useCallback(
    (id: string, patch: Partial<Berita>) =>
      simpan(beritaAdmin.map((b) => (b.id === id ? { ...b, ...patch } : b))),
    [beritaAdmin, simpan],
  );

  const hapusBerita = useCallback(
    (id: string) => simpan(beritaAdmin.filter((b) => b.id !== id)),
    [beritaAdmin, simpan],
  );

  const login = useCallback((username: string, password: string) => {
    if (
      username.trim() !== KREDENSIAL_DEMO.username ||
      password !== KREDENSIAL_DEMO.password
    ) {
      return { ok: false, pesan: "Username atau password salah." };
    }
    const s: SesiAdmin = {
      username: KREDENSIAL_DEMO.username,
      role: "admin",
      token: `demo.${btoa(`${username}:${Date.now()}`)}.token`,
      masuk_pada: new Date().toISOString(),
    };
    setSesi(s);
    try {
      localStorage.setItem(KUNCI_SESI, JSON.stringify(s));
    } catch {
      /* abaikan */
    }
    return { ok: true };
  }, []);

  const logout = useCallback(() => {
    setSesi(null);
    try {
      localStorage.removeItem(KUNCI_SESI);
    } catch {
      /* abaikan */
    }
  }, []);

  const berita = useMemo(
    () =>
      [...BERITA, ...beritaAdmin].sort((a, b) =>
        b.tanggal_terbit.localeCompare(a.tanggal_terbit),
      ),
    [beritaAdmin],
  );

  const nilai = useMemo(
    () => ({
      berita,
      beritaAdmin,
      tambahBerita,
      perbaruiBerita,
      hapusBerita,
      sesi,
      login,
      logout,
      siap,
    }),
    [
      berita,
      beritaAdmin,
      tambahBerita,
      perbaruiBerita,
      hapusBerita,
      sesi,
      login,
      logout,
      siap,
    ],
  );

  return <Ctx.Provider value={nilai}>{children}</Ctx.Provider>;
}

export function useToko() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useToko harus dipakai di dalam <PenyediaData>");
  return c;
}
