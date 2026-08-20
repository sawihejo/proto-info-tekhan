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
import type { MetaApi, SumberApi } from "./api";
import { GalatApi, login as loginApi, periksaSesi } from "./api-admin";
import type { Berita, SesiAdmin } from "./types";

const KUNCI_SESI = "dashboard.sesi_admin";

interface Toko {
  /** berita dari backend (crawler + input admin, keduanya dari database) */
  berita: Berita[];
  /** angka nyata isi database — null bila backend tidak terjangkau */
  meta: MetaApi | null;
  /** daftar sumber apa adanya dari database, untuk halaman transparansi */
  sumber: SumberApi[];
  sesi: SesiAdmin | null;
  login: (
    username: string,
    password: string,
  ) => Promise<{ ok: boolean; pesan?: string }>;
  logout: () => void;
  /** true setelah localStorage terbaca — cegah flicker/hydration mismatch */
  siap: boolean;
}

const Ctx = createContext<Toko | null>(null);

/**
 * `beritaDasar` diambil di Server Component lalu diturunkan ke sini sebagai
 * prop — bukan di-fetch di dalam efek. Selain mengikuti panduan Next.js 16,
 * ini menghindari useEffect+setState yang dilarang aturan lint
 * `react-hooks/set-state-in-effect` (lihat lib/api.ts).
 *
 * Berita hasil input admin TIDAK lagi disimpan terpisah di localStorage.
 * Dulu begitu karena backend belum ada, dan akibatnya berita yang diinput
 * hanya terlihat di peramban yang menginputnya — tidak berguna untuk sistem
 * yang dipakai lebih dari satu orang. Sekarang semuanya tersimpan di database
 * dan datang lewat jalur yang sama dengan berita crawler; yang dibedakan
 * hanyalah `asal_input`, persis seperti yang diminta brief bagian 4.
 */
export function PenyediaData({
  children,
  beritaDasar = [],
  meta = null,
  sumber = [],
}: {
  children: ReactNode;
  beritaDasar?: Berita[];
  meta?: MetaApi | null;
  sumber?: SumberApi[];
}) {
  const [sesi, setSesi] = useState<SesiAdmin | null>(null);
  const [siap, setSiap] = useState(false);

  useEffect(() => {
    let batal = false;

    const muat = async () => {
      let tersimpan: SesiAdmin | null = null;
      try {
        const s = localStorage.getItem(KUNCI_SESI);
        if (s) tersimpan = JSON.parse(s) as SesiAdmin;
      } catch {
        /* data lama yang tidak terbaca */
      }

      // Token diverifikasi ke backend, bukan sekadar dipercaya karena ada di
      // localStorage. Token bisa saja sudah kedaluwarsa sejak kunjungan
      // terakhir — dan menampilkan panel admin lebih dulu lalu gagal pada aksi
      // pertama jauh lebih membingungkan daripada langsung diminta masuk lagi.
      if (tersimpan?.token) {
        try {
          const segar = await periksaSesi(tersimpan.token);
          tersimpan = {
            username: segar.username,
            role: "admin",
            token: segar.token,
            masuk_pada: tersimpan.masuk_pada,
          };
          localStorage.setItem(KUNCI_SESI, JSON.stringify(tersimpan));
        } catch (e) {
          // Hanya 401 yang berarti sesinya memang tidak berlaku. Backend mati
          // (status 0) tidak boleh ikut menghapus sesi — kalau iya, admin
          // terlempar keluar tiap kali API sedang di-restart.
          if (e instanceof GalatApi && e.status === 401) {
            localStorage.removeItem(KUNCI_SESI);
            tersimpan = null;
          }
        }
      }

      if (!batal) {
        setSesi(tersimpan);
        setSiap(true);
      }
    };

    void muat();
    return () => {
      batal = true;
    };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    try {
      const hasil = await loginApi(username.trim(), password);
      const s: SesiAdmin = {
        username: hasil.username,
        role: "admin",
        token: hasil.token,
        masuk_pada: new Date().toISOString(),
      };
      setSesi(s);
      try {
        localStorage.setItem(KUNCI_SESI, JSON.stringify(s));
      } catch {
        /* penyimpanan penuh / mode privat */
      }
      return { ok: true };
    } catch (e) {
      return {
        ok: false,
        pesan: e instanceof Error ? e.message : "Gagal masuk.",
      };
    }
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
      [...beritaDasar].sort((a, b) =>
        b.tanggal_terbit.localeCompare(a.tanggal_terbit),
      ),
    [beritaDasar],
  );

  const nilai = useMemo(
    () => ({ berita, meta, sumber, sesi, login, logout, siap }),
    [berita, meta, sumber, sesi, login, logout, siap],
  );

  return <Ctx.Provider value={nilai}>{children}</Ctx.Provider>;
}

export function useToko() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useToko harus dipakai di dalam <PenyediaData>");
  return c;
}
