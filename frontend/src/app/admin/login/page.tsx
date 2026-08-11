"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { KREDENSIAL_DEMO, useToko } from "@/lib/store";

export default function LoginPage() {
  const router = useRouter();
  const { login, sesi, siap } = useToko();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [galat, setGalat] = useState<string | null>(null);
  const [proses, setProses] = useState(false);

  useEffect(() => {
    if (siap && sesi) router.replace("/admin");
  }, [siap, sesi, router]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    setProses(true);
    setGalat(null);
    const hasil = login(username, password);
    if (hasil.ok) {
      router.push("/admin");
    } else {
      setGalat(hasil.pesan ?? "Gagal masuk.");
      setProses(false);
    }
  };

  return (
    <main className="flex justify-center py-6">
      <div className="neu w-full max-w-md p-8">
        <p className="label-xs">Akses terbatas</p>
        <h1 className="mt-2 text-xl font-semibold tracking-tight">
          Masuk Panel Admin
        </h1>
        <p className="mt-2 text-xs leading-relaxed text-[var(--ink-soft)]">
          Dashboard publik dapat diakses tanpa akun. Login hanya diperlukan
          untuk menambah dan menyunting berita secara manual.
        </p>

        <form onSubmit={submit} className="mt-6 flex flex-col gap-4">
          <label className="flex flex-col gap-1.5">
            <span className="label-xs">Username</span>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              className="neu-in w-full px-4 py-2.5 text-sm outline-none"
              placeholder="admin"
              required
            />
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="label-xs">Password</span>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              className="neu-in w-full px-4 py-2.5 text-sm outline-none"
              placeholder="••••••••"
              required
            />
          </label>

          {galat && (
            <p className="neu-in px-4 py-2.5 text-xs font-medium text-[#c0392b]">
              {galat}
            </p>
          )}

          <button
            type="submit"
            disabled={proses}
            className="neu-flat neu-press mt-1 cursor-pointer rounded-full px-5 py-3 text-sm font-semibold text-[var(--accent)] disabled:opacity-60"
          >
            {proses ? "Memverifikasi…" : "Masuk"}
          </button>
        </form>

        <div className="neu-in mt-6 p-4">
          <p className="label-xs">Kredensial demo prototipe</p>
          <p className="mt-1.5 font-mono text-xs">
            {KREDENSIAL_DEMO.username} / {KREDENSIAL_DEMO.password}
          </p>
          <p className="mt-2 text-[10px] leading-relaxed text-[var(--ink-faint)]">
            Verifikasi masih dilakukan di sisi klien karena backend belum
            terhubung. Pada sistem sebenarnya kredensial diperiksa FastAPI
            dengan hash bcrypt dan sesi dipegang lewat JWT.
          </p>
        </div>
      </div>
    </main>
  );
}
