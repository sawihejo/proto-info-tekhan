"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { MATRA_LIST, NEGARA, negaraByKode } from "@/lib/mock-data";
import { prosesPipelineAI } from "@/lib/ai-sim";
import { useToko } from "@/lib/store";
import type { BentukKerjaSama, Berita, Matra, TierSumber } from "@/lib/types";
import { BENTUK_LIST } from "@/lib/mock-data";
import { Card, SectionTitle, Stat, Tag } from "@/components/ui";

const TIER: TierSumber[] = ["Resmi", "Spesialis Pertahanan", "Media Umum"];

const KOSONG = {
  judul: "",
  media: "",
  url: "",
  tanggal: "2026-08-10",
  negara: "IDN",
  matra: "Darat" as Matra,
  bentuk: "Pengembangan Domestik" as BentukKerjaSama,
  tier: "Media Umum" as TierSumber,
  teks: "",
};

export default function AdminPage() {
  const router = useRouter();
  const { sesi, siap, beritaAdmin, tambahBerita, hapusBerita, perbaruiBerita } =
    useToko();

  const [form, setForm] = useState(KOSONG);
  const [proses, setProses] = useState(false);
  const [hasil, setHasil] = useState<Berita | null>(null);
  const [editId, setEditId] = useState<string | null>(null);

  useEffect(() => {
    if (siap && !sesi) router.replace("/admin/login");
  }, [siap, sesi, router]);

  const statistik = useMemo(() => {
    const perMatra = new Map<string, number>();
    for (const b of beritaAdmin)
      perMatra.set(b.matra, (perMatra.get(b.matra) ?? 0) + 1);
    return { total: beritaAdmin.length, matra: perMatra.size };
  }, [beritaAdmin]);

  if (!siap || !sesi) {
    return (
      <main className="neu p-8 text-sm text-[var(--ink-soft)]">
        Memeriksa sesi…
      </main>
    );
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setProses(true);
    setHasil(null);

    const olahan = await prosesPipelineAI({
      judul: form.judul,
      teks: form.teks,
      negara_nama: negaraByKode(form.negara).nama,
      tanggal: form.tanggal,
    });

    const baru: Berita = {
      id: `adm-${Date.now().toString(36)}`,
      judul: form.judul,
      url: form.url.trim() || "#",
      nama_media: form.media || "Input manual",
      tier: form.tier,
      tanggal_terbit: form.tanggal,
      tanggal_crawl: new Date().toISOString().slice(0, 10),
      bahasa: "id",
      negara_kode: form.negara,
      negara_terlibat: form.negara === "IDN" ? [] : ["IDN"],
      role: "pelaku",
      // Label admin dipakai sebagai nilai final; prediksi AI disimpan
      // berdampingan sebagai bahan evaluasi confusion matrix.
      matra: form.matra,
      matra_ai: olahan.matra,
      bentuk: form.bentuk,
      confidence: olahan.confidence,
      entitas: olahan.entitas,
      asal_input: "admin_input",
      ditambahkan_oleh: sesi.username,
      ringkasan: olahan.ringkasan,
    };

    tambahBerita(baru);
    setHasil(baru);
    setForm({ ...KOSONG, tanggal: form.tanggal });
    setProses(false);
  };

  const set = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) =>
    setForm((f) => ({ ...f, [k]: v }));

  return (
    <main className="flex flex-col gap-6">
      <div className="neu flex flex-wrap items-center gap-4 p-5">
        <div>
          <p className="label-xs">Panel Admin</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight">
            Kelola Berita Manual
          </h1>
          <p className="mt-1 text-xs text-[var(--ink-soft)]">
            Masuk sebagai <strong>{sesi.username}</strong> · sesi dimulai{" "}
            {new Date(sesi.masuk_pada).toLocaleString("id-ID")}
          </p>
        </div>
        <div className="ml-auto grid grid-cols-2 gap-3">
          <Stat label="Berita manual" value={statistik.total} />
          <Stat label="Matra tercakup" value={statistik.matra} sub="dari 5" />
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        {/* Form input */}
        <Card>
          <SectionTitle
            title="Tambah berita"
            hint="Teks pada kolom isi otomatis diproses pipeline AI yang sama dengan alur crawler."
          />
          <form onSubmit={submit} className="flex flex-col gap-4">
            <label className="flex flex-col gap-1.5">
              <span className="label-xs">Judul berita</span>
              <input
                value={form.judul}
                onChange={(e) => set("judul", e.target.value)}
                required
                className="neu-in px-4 py-2.5 text-sm outline-none"
                placeholder="Judul lengkap berita"
              />
            </label>

            <div className="grid gap-4 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5">
                <span className="label-xs">Nama media / sumber</span>
                <input
                  value={form.media}
                  onChange={(e) => set("media", e.target.value)}
                  required
                  className="neu-in px-4 py-2.5 text-sm outline-none"
                  placeholder="mis. Janes"
                />
              </label>
              <label className="flex flex-col gap-1.5">
                <span className="label-xs">Tier kredibilitas</span>
                <select
                  value={form.tier}
                  onChange={(e) => set("tier", e.target.value as TierSumber)}
                  className="neu-in px-4 py-2.5 text-sm outline-none"
                >
                  {TIER.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="flex flex-col gap-1.5">
              <span className="label-xs">Link sumber (opsional)</span>
              <input
                value={form.url}
                onChange={(e) => set("url", e.target.value)}
                className="neu-in px-4 py-2.5 text-sm outline-none"
                placeholder="https://…"
              />
            </label>

            <div className="grid gap-4 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5">
                <span className="label-xs">Tanggal terbit</span>
                <input
                  type="date"
                  value={form.tanggal}
                  onChange={(e) => set("tanggal", e.target.value)}
                  required
                  className="neu-in px-4 py-2.5 text-sm outline-none"
                />
              </label>
              <label className="flex flex-col gap-1.5">
                <span className="label-xs">Negara</span>
                <select
                  value={form.negara}
                  onChange={(e) => set("negara", e.target.value)}
                  className="neu-in px-4 py-2.5 text-sm outline-none"
                >
                  {NEGARA.map((n) => (
                    <option key={n.kode} value={n.kode}>
                      {n.nama}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5">
                <span className="label-xs">Matra (label acuan)</span>
                <select
                  value={form.matra}
                  onChange={(e) => set("matra", e.target.value as Matra)}
                  className="neu-in px-4 py-2.5 text-sm outline-none"
                >
                  {MATRA_LIST.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex flex-col gap-1.5">
                <span className="label-xs">Bentuk kerja sama</span>
                <select
                  value={form.bentuk}
                  onChange={(e) =>
                    set("bentuk", e.target.value as BentukKerjaSama)
                  }
                  className="neu-in px-4 py-2.5 text-sm outline-none"
                >
                  {BENTUK_LIST.map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="flex flex-col gap-1.5">
              <span className="label-xs">Teks berita / ringkasan mentah</span>
              <textarea
                value={form.teks}
                onChange={(e) => set("teks", e.target.value)}
                required
                rows={7}
                className="neu-in scroll-slim resize-y px-4 py-3 text-sm leading-relaxed outline-none"
                placeholder="Tempelkan isi berita di sini. Teks ini yang dikirim ke pipeline AI untuk diekstrak menjadi 5W1H dan ringkasan paragraf."
              />
            </label>

            <button
              type="submit"
              disabled={proses}
              className="neu-flat neu-press cursor-pointer rounded-full px-5 py-3 text-sm font-semibold text-[var(--accent)] disabled:opacity-60"
            >
              {proses
                ? "Memproses lewat pipeline AI…"
                : "Simpan & proses dengan AI"}
            </button>

            <p className="text-[10px] leading-relaxed text-[var(--ink-faint)]">
              Pipeline di prototipe ini masih simulasi sisi frontend. Pada sistem
              sebenarnya, teks dikirim ke FastAPI lalu diproses Claude API dengan
              prompt terstruktur yang identik dengan alur crawler.
            </p>
          </form>
        </Card>

        {/* Hasil pipeline + daftar */}
        <div className="flex flex-col gap-6">
          {hasil && (
            <Card className="rise">
              <SectionTitle
                title="Hasil pemrosesan"
                hint="Keluaran pipeline untuk berita yang baru disimpan."
              />
              <p className="text-sm font-medium">{hasil.judul}</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                <Tag>{negaraByKode(hasil.negara_kode).nama}</Tag>
                <Tag>label admin: {hasil.matra}</Tag>
                <Tag>
                  prediksi AI: {hasil.matra_ai} ({hasil.confidence.toFixed(2)})
                </Tag>
              </div>
              {hasil.matra_ai && hasil.matra_ai !== hasil.matra && (
                <p className="neu-in mt-3 px-3.5 py-2.5 text-[11px] leading-relaxed text-[#c07a22]">
                  Label admin dan prediksi AI berbeda. Yang dipakai untuk
                  tampilan adalah label admin; pasangan keduanya tersimpan
                  sebagai bahan penyusunan confusion matrix.
                </p>
              )}
              <div className="neu-in mt-4 p-4">
                <p className="label-xs mb-1.5">Ringkasan paragraf</p>
                <p className="text-[13px] leading-relaxed">
                  {hasil.ringkasan.ringkasan_paragraf}
                </p>
              </div>
              {hasil.entitas.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <span className="label-xs mr-1 self-center">Entitas</span>
                  {hasil.entitas.map((e) => (
                    <Tag key={e}>{e}</Tag>
                  ))}
                </div>
              )}
            </Card>
          )}

          <Card>
            <SectionTitle
              title="Berita hasil input manual"
              hint="Tersimpan di peramban ini. Data contoh bawaan bersifat read-only."
              right={
                <span className="neu-in rounded-full px-3 py-1 text-[11px] font-semibold tabular-nums">
                  {beritaAdmin.length}
                </span>
              }
            />

            {beritaAdmin.length === 0 ? (
              <div className="neu-in flex h-32 items-center justify-center px-6 text-center text-xs text-[var(--ink-soft)]">
                Belum ada berita yang diinput manual.
              </div>
            ) : (
              <ul className="scroll-slim flex max-h-[420px] flex-col gap-3 overflow-y-auto pr-1">
                {beritaAdmin.map((b) => (
                  <li key={b.id} className="neu-flat rounded-[18px] p-4">
                    {editId === b.id ? (
                      <div className="flex flex-col gap-2">
                        <input
                          defaultValue={b.judul}
                          onBlur={(e) =>
                            perbaruiBerita(b.id, { judul: e.target.value })
                          }
                          className="neu-in w-full px-3 py-2 text-sm outline-none"
                        />
                        <div className="flex flex-wrap gap-2">
                          <select
                            defaultValue={b.matra}
                            onChange={(e) =>
                              perbaruiBerita(b.id, {
                                matra: e.target.value as Matra,
                              })
                            }
                            className="neu-in px-3 py-2 text-xs outline-none"
                          >
                            {MATRA_LIST.map((m) => (
                              <option key={m} value={m}>
                                {m}
                              </option>
                            ))}
                          </select>
                          <select
                            defaultValue={b.negara_kode}
                            onChange={(e) =>
                              perbaruiBerita(b.id, {
                                negara_kode: e.target.value,
                              })
                            }
                            className="neu-in px-3 py-2 text-xs outline-none"
                          >
                            {NEGARA.map((n) => (
                              <option key={n.kode} value={n.kode}>
                                {n.nama}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            onClick={() => setEditId(null)}
                            className="neu-flat neu-press ml-auto cursor-pointer rounded-full px-4 py-2 text-xs font-semibold text-[var(--accent)]"
                          >
                            Selesai
                          </button>
                        </div>
                      </div>
                    ) : (
                      <>
                        <p className="text-sm leading-snug font-medium">
                          {b.judul}
                        </p>
                        <div className="mt-2 flex flex-wrap items-center gap-1.5">
                          <Tag>{negaraByKode(b.negara_kode).nama}</Tag>
                          <Tag>{b.matra}</Tag>
                          <Tag>{b.tanggal_terbit}</Tag>
                          <div className="ml-auto flex gap-2">
                            <button
                              type="button"
                              onClick={() => setEditId(b.id)}
                              className="neu-flat neu-press cursor-pointer rounded-full px-3 py-1.5 text-[11px] font-medium text-[var(--ink-soft)]"
                            >
                              Sunting
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                if (confirm(`Hapus berita "${b.judul}"?`))
                                  hapusBerita(b.id);
                              }}
                              className="neu-flat neu-press cursor-pointer rounded-full px-3 py-1.5 text-[11px] font-medium text-[#c0392b]"
                            >
                              Hapus
                            </button>
                          </div>
                        </div>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </main>
  );
}
