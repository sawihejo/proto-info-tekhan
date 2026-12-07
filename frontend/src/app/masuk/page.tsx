"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

/**
 * Halaman login, dipakai SEMUA peran (langkah B, login wajib), bukan lagi
 * khusus admin. Dulu di /admin/login; dipindah ke sini karena Pengguna
 * (atasan) dan Pengelola juga wajib login sekarang, dan mengarahkan mereka
 * ke URL bernama "admin" membingungkan.
 *
 * Submit ke POST /api/sesi (route handler Next.js), BUKAN memanggil
 * lib/api-admin.ts langsung ke backend: route handler itu yang menaruh
 * token sebagai cookie httpOnly (lib/sesi-server.ts), sesuatu yang tidak
 * bisa dilakukan dari komponen client biasa.
 */
function FormMasuk() {
  const router = useRouter();
  const params = useSearchParams();
  const lanjut = params.get("lanjut");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [galat, setGalat] = useState<string | null>(null);
  const [proses, setProses] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setProses(true);
    setGalat(null);
    try {
      const res = await fetch("/api/sesi", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const teks = await res.text();
      if (!res.ok) {
        let pesan = teks;
        try {
          const j = JSON.parse(teks);
          if (typeof j.detail === "string") pesan = j.detail;
        } catch {
          /* bukan JSON */
        }
        setGalat(pesan || "Gagal masuk.");
        setProses(false);
        return;
      }
      router.replace(lanjut && lanjut.startsWith("/") ? lanjut : "/");
      // Server Component (root layout, TopBar) perlu membaca ulang cookie
      // yang baru saja di-set, tanpa ini navigasi terasa "belum login".
      router.refresh();
    } catch {
      setGalat("Tidak dapat menghubungi server. Coba lagi.");
      setProses(false);
    }
  };

  return (
    <main className="flex min-h-[80vh] items-center justify-center px-0 py-4 sm:py-10">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-[28px] shadow-[0_30px_80px_-20px_rgba(0,0,0,0.55)] sm:grid-cols-2">
        {/* Panel identitas, gradien teal gelap + pola radar/garis, dekoratif
            murni (aria-hidden). Disembunyikan di layar sempit dan diganti pita
            ringkas di atas form supaya form tetap jadi fokus utama di ponsel. */}
        <div
          aria-hidden
          className="relative hidden flex-col justify-between overflow-hidden p-10 sm:flex"
          style={{
            background:
              "radial-gradient(130% 110% at 15% 15%, #1d4f49 0%, #0f2e2a 45%, #0a1f1c 100%)",
          }}
        >
          <svg
            className="pointer-events-none absolute inset-0 h-full w-full opacity-[0.35]"
            viewBox="0 0 400 520"
            preserveAspectRatio="xMidYMid slice"
            fill="none"
          >
            {[80, 160, 240, 320, 400].map((y) => (
              <path
                key={y}
                d={`M -20 ${y} C 90 ${y - 40}, 170 ${y + 40}, 420 ${y - 10}`}
                stroke="#3fd0c0"
                strokeOpacity="0.25"
                strokeWidth="1"
              />
            ))}
            <circle
              cx="90"
              cy="330"
              r="150"
              stroke="#3fd0c0"
              strokeOpacity="0.18"
              strokeWidth="1"
            />
            <circle
              cx="90"
              cy="330"
              r="95"
              stroke="#3fd0c0"
              strokeOpacity="0.22"
              strokeWidth="1"
            />
            <circle
              cx="90"
              cy="330"
              r="45"
              stroke="#3fd0c0"
              strokeOpacity="0.28"
              strokeWidth="1"
            />
          </svg>

          <div className="relative flex flex-1 items-center justify-center">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/logo-aluta.png"
              alt=""
              width={200}
              height={200}
              className="h-44 w-44"
            />
          </div>

          <div className="relative">
            <div className="flex items-end gap-5 text-[#3fd0c0]/45">
              <svg viewBox="0 0 100 50" className="h-8 w-auto" fill="currentColor">
                <path d="M6 36h88l-7 10H13z" />
                <path d="M28 36l6-13h32l6 13z" />
                <rect x="64" y="27" width="34" height="4" />
              </svg>
              <svg viewBox="0 0 100 50" className="h-9 w-auto" fill="currentColor">
                <path d="M3 34h94l-11 12H14z" />
                <path d="M28 34v-8h13v-9h15v9h12v8z" />
                <rect x="48" y="6" width="2.5" height="11" />
                <path d="M14 34v-5h9v5z" />
              </svg>
              <svg viewBox="0 0 100 100" className="h-11 w-auto" fill="currentColor">
                <path d="M50 4l5 22 40 24v8L55 46l-3 20 11 10v5L50 76l-13 5v-5l11-10-3-20L5 58v-8l40-24z" />
              </svg>
            </div>
            <p className="mt-4 max-w-[22ch] text-[15px] leading-relaxed text-[#a9d9d2]">
              Pemantauan OSINT teknologi pertahanan, Indonesia dan 10 negara
              mitra kerja sama militer.
            </p>
          </div>

          {["12%", "32%", "52%", "72%", "92%"].map((left) => (
            <span
              key={left}
              className="absolute bottom-5 text-[#3fd0c0]/35"
              style={{ left }}
            >
              +
            </span>
          ))}
        </div>

        {/* Pita ringkas pengganti panel identitas di layar sempit. */}
        <div
          className="flex items-center gap-3 p-6 sm:hidden"
          style={{
            background:
              "radial-gradient(130% 160% at 10% 0%, #1d4f49 0%, #0f2e2a 55%, #0a1f1c 100%)",
          }}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/logo-aluta.png"
            alt="ALUTA"
            width={48}
            height={48}
            className="h-12 w-12"
          />
        </div>

        {/* Form. */}
        <div className="bg-[#161a20] p-8 sm:p-10">
          <p className="text-xs font-semibold tracking-[0.14em] text-[#6d7787] uppercase">
            Akses terbatas
          </p>
          <h1 className="mt-2 text-xl font-semibold tracking-tight text-white">
            Masuk Dashboard
          </h1>
          <p className="mt-2 text-xs leading-relaxed text-[#9aa5b4]">
            Seluruh dashboard memerlukan akun (Pengguna, Pengelola, atau Admin).
            Akun dibuat oleh Admin, tidak ada pendaftaran mandiri.
          </p>

          <form onSubmit={submit} className="mt-6 flex flex-col gap-4">
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-semibold tracking-[0.1em] text-[#6d7787] uppercase">
                Username
              </span>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="username"
                className="w-full rounded-xl border border-white/10 bg-[#1c2128] px-4 py-2.5 text-sm text-white placeholder:text-[#5c6672] outline-none focus:border-[#3fd0c0]/50"
                placeholder="username"
                required
              />
            </label>

            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-semibold tracking-[0.1em] text-[#6d7787] uppercase">
                Password
              </span>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                className="w-full rounded-xl border border-white/10 bg-[#1c2128] px-4 py-2.5 text-sm text-white placeholder:text-[#5c6672] outline-none focus:border-[#3fd0c0]/50"
                placeholder="password"
                required
              />
            </label>

            {galat && (
              <p className="rounded-xl border border-[#c0392b]/30 bg-[#c0392b]/10 px-4 py-2.5 text-xs leading-relaxed font-medium text-[#ff8a75]">
                {galat}
              </p>
            )}

            <button
              type="submit"
              disabled={proses}
              className="mt-1 cursor-pointer rounded-xl border border-white/10 bg-[#1c2128] px-5 py-3 text-sm font-semibold text-[#3fd0c0] transition-colors hover:border-[#3fd0c0]/40 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {proses ? "Memverifikasi…" : "Masuk"}
            </button>
          </form>

          <div className="mt-6 rounded-xl border border-white/10 bg-[#1c2128] p-4">
            <p className="text-xs font-semibold tracking-[0.1em] text-[#6d7787] uppercase">
              Verifikasi
            </p>
            <p className="mt-1.5 text-[15px] leading-relaxed text-[#9aa5b4]">
              Kredensial diperiksa FastAPI terhadap hash bcrypt di database.
              Sesi dipegang lewat cookie httpOnly, masa berlaku dan syarat
              keaktifannya berbeda per peran (admin paling ketat), dan token
              tidak pernah bisa dibaca JavaScript di peramban.
            </p>
            <p className="mt-2 text-[15px] leading-relaxed text-[#6d7787]">
              Lupa kata sandi atau perlu akun baru? Hubungi Admin.
            </p>
          </div>
        </div>
      </div>
    </main>
  );
}

export default function MasukPage() {
  return (
    <Suspense fallback={null}>
      <FormMasuk />
    </Suspense>
  );
}
