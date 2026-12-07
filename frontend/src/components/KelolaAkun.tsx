"use client";

import { useCallback, useEffect, useState } from "react";
import { Card, SectionTitle, Tag } from "@/components/ui";
import {
  ambilAkun,
  buatAkun,
  GalatApi,
  ubahAkun,
  type AkunApi,
} from "@/lib/api-admin";
import { useSesi } from "@/lib/sesi";
import type { Peran } from "@/lib/types";

const PERAN_LIST: Peran[] = ["pengguna", "pengelola", "admin"];
const LABEL_PERAN: Record<Peran, string> = {
  pengguna: "Pengguna",
  pengelola: "Pengelola",
  admin: "Admin",
};

const FORM_KOSONG = { username: "", password: "", role: "pengguna" as Peran };

/**
 * Isi halaman Kelola Akun (/admin/akun, peran admin saja).
 *
 * Client Component murni: penjagaan akses sudah selesai di
 * app/admin/akun/page.tsx (Server Component) sebelum ini pernah dirender,
 * jadi di sini tinggal fokus pada CRUD akun lewat lib/api-admin.ts (yang
 * lewat /api/teruskan, membaca token dari cookie di server).
 */
export default function KelolaAkun() {
  const { sesi, logout } = useSesi();
  const [akun, setAkun] = useState<AkunApi[]>([]);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState<string | null>(null);
  const [versi, setVersi] = useState(0);
  const segarkan = useCallback(() => setVersi((v) => v + 1), []);

  const [form, setForm] = useState(FORM_KOSONG);
  const [mengirim, setMengirim] = useState(false);
  const [sibuk, setSibuk] = useState<number | null>(null);

  useEffect(() => {
    let batal = false;
    ambilAkun()
      .then((data) => {
        if (!batal) {
          setAkun(data);
          setGalat(null);
        }
      })
      .catch((e) => {
        if (batal) return;
        if (e instanceof GalatApi && e.status === 401) {
          void logout();
          return;
        }
        setGalat(e instanceof Error ? e.message : String(e));
      })
      .finally(() => {
        if (!batal) setMemuat(false);
      });
    return () => {
      batal = true;
    };
  }, [versi, logout]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMengirim(true);
    setGalat(null);
    try {
      await buatAkun(form);
      setForm(FORM_KOSONG);
      segarkan();
    } catch (e) {
      setGalat(e instanceof Error ? e.message : String(e));
    } finally {
      setMengirim(false);
    }
  };

  const ubah = async (id: number, patch: Parameters<typeof ubahAkun>[1]) => {
    setSibuk(id);
    setGalat(null);
    try {
      await ubahAkun(id, patch);
      segarkan();
    } catch (e) {
      setGalat(e instanceof Error ? e.message : String(e));
    } finally {
      setSibuk(null);
    }
  };

  return (
    <main className="flex flex-col gap-4 sm:gap-6">
      <div className="neu p-4 sm:p-5">
        <p className="label-xs">Panel Admin</p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight">
          Kelola Akun
        </h1>
        <p className="mt-1 text-xs text-[var(--ink-soft)]">
          Tambah akun baru, ubah peran, nonaktifkan, atau reset kata sandi.
          Hanya peran Admin yang bisa membuka halaman ini.
        </p>
      </div>

      {galat && (
        <div className="neu-in rounded-xl px-4 py-3 text-xs leading-relaxed text-[#c0392b]">
          {galat}
        </div>
      )}

      <Card>
        <SectionTitle
          title="Tambah akun"
          hint="Password minimal 8 karakter."
        />
        <form
          onSubmit={submit}
          className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto_auto]"
        >
          <input
            value={form.username}
            onChange={(e) => setForm((f) => ({ ...f, username: e.target.value }))}
            placeholder="username"
            required
            minLength={3}
            className="neu-in px-3 py-2 text-sm outline-none"
          />
          <input
            type="password"
            value={form.password}
            onChange={(e) => setForm((f) => ({ ...f, password: e.target.value }))}
            placeholder="password"
            required
            minLength={8}
            className="neu-in px-3 py-2 text-sm outline-none"
          />
          <select
            value={form.role}
            onChange={(e) =>
              setForm((f) => ({ ...f, role: e.target.value as Peran }))
            }
            className="neu-in px-3 py-2 text-xs outline-none"
          >
            {PERAN_LIST.map((r) => (
              <option key={r} value={r}>
                {LABEL_PERAN[r]}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={mengirim}
            className="neu-flat neu-press cursor-pointer rounded-full px-4 py-2 text-xs font-semibold text-[var(--accent-text)] disabled:opacity-60"
          >
            {mengirim ? "Menyimpan…" : "Tambah"}
          </button>
        </form>
      </Card>

      <Card>
        <SectionTitle title="Daftar akun" hint={`${akun.length} akun terdaftar`} />
        {memuat ? (
          <div className="neu-in flex h-24 items-center justify-center text-xs text-[var(--ink-soft)]">
            Memuat akun…
          </div>
        ) : (
          <ul className="flex flex-col gap-3">
            {akun.map((a) => {
              const diriSendiri = a.username === sesi?.username;
              return (
                <li key={a.id} className="neu-flat rounded-[18px] p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-medium">{a.username}</p>
                    <Tag>{LABEL_PERAN[a.role as Peran] ?? a.role}</Tag>
                    <Tag>{a.aktif ? "aktif" : "nonaktif"}</Tag>
                    {diriSendiri && <Tag>akun Anda</Tag>}

                    <div className="ml-auto flex flex-wrap gap-2">
                      <select
                        value={a.role}
                        disabled={sibuk === a.id || diriSendiri}
                        onChange={(e) => void ubah(a.id, { role: e.target.value })}
                        title={
                          diriSendiri
                            ? "Tidak bisa mengubah peran akun sendiri"
                            : undefined
                        }
                        className="neu-in px-2.5 py-1.5 text-[15px] outline-none disabled:opacity-50"
                      >
                        {PERAN_LIST.map((r) => (
                          <option key={r} value={r}>
                            {LABEL_PERAN[r]}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        disabled={sibuk === a.id || diriSendiri}
                        title={
                          diriSendiri
                            ? "Tidak bisa menonaktifkan akun sendiri"
                            : undefined
                        }
                        onClick={() => void ubah(a.id, { aktif: !a.aktif })}
                        className="neu-flat neu-press cursor-pointer rounded-full px-3 py-1.5 text-[15px] font-medium text-[var(--ink-soft)] disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {a.aktif ? "Nonaktifkan" : "Aktifkan"}
                      </button>
                      <button
                        type="button"
                        disabled={sibuk === a.id}
                        onClick={() => {
                          const baru = prompt(
                            `Password baru untuk ${a.username} (minimal 8 karakter):`,
                          );
                          if (baru && baru.length >= 8) void ubah(a.id, { password: baru });
                        }}
                        className="neu-flat neu-press cursor-pointer rounded-full px-3 py-1.5 text-[15px] font-medium text-[var(--ink-soft)] disabled:opacity-50"
                      >
                        Reset password
                      </button>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Card>
    </main>
  );
}
