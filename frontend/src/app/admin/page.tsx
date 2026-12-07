"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Card, SectionTitle, Stat, Tag } from "@/components/ui";
import {
  ambilAntrean,
  ambilBeritaSegar,
  GalatApi,
  hapusBerita as hapusApi,
  prosesUlang as prosesUlangApi,
  statusProses,
  suntingBerita as suntingApi,
  tambahBerita as tambahApi,
  type Antrean,
} from "@/lib/api-admin";
import {
  BENTUK_LIST,
  KATEGORI_TAMBAHAN_LIST,
  LABEL_BENTUK,
  LABEL_KATEGORI_TAMBAHAN,
  LABEL_MATRA,
  MATRA_LIST,
  NEGARA,
  labelKlasifikasiOperasi,
  labelPrediksiAsli,
  negaraByKode,
  prediksiAiBerbeda,
} from "@/lib/mock-data";
import { useSesi } from "@/lib/sesi";
import type {
  BentukKerjaSama,
  Berita,
  KategoriTambahan,
  Matra,
  TierSumber,
} from "@/lib/types";

const TIER: TierSumber[] = ["Resmi", "Spesialis Pertahanan", "Media Umum"];

/** Jeda polling status pemrosesan AI.
 *
 * Satu artikel butuh ~60 detik, jadi 4 detik memberi ~15 kali pemeriksaan,
 * cukup rapat supaya panel terasa hidup, cukup jarang supaya tidak membanjiri
 * backend dengan permintaan yang hampir selalu menjawab hal yang sama. */
const JEDA_POLL_MS = 4000;

const KOSONG = {
  judul: "",
  media: "",
  url: "",
  tanggal: new Date().toISOString().slice(0, 10),
  negara: "IDN",
  terlibat: [] as string[],
  // "kebijakan-umum" default (bukan lagi "lintas-matra"): satu nilai
  // gabungan dari 6 kemungkinan (3 matra + 3 kategori tambahan), backend
  // yang memecahnya ke kolom matra/kategori_tambahan yang tepat.
  klasifikasiOperasi: "kebijakan-umum" as Matra | KategoriTambahan,
  bentuk: "pengembangan-domestik" as BentukKerjaSama,
  tier: "Media Umum" as TierSumber,
  teks: "",
};

/** Berita yang sedang ditunggu hasil pemrosesan AI-nya. */
interface Dipantau {
  id: number;
  judul: string;
  status: string;
  catatan: string | null;
  /** Jam saat diantre, SUDAH diformat. Disimpan sebagai teks, bukan angka,
   *  karena menghitung "sekian detik lalu" pada saat render memanggil
   *  Date.now() di dalam render, sumber hasil yang berubah-ubah tiap render
   *  ulang, dan React 19 memang melarangnya. */
  sejak: string;
}

const jamSekarang = () =>
  new Date().toLocaleTimeString("id-ID", {
    hour: "2-digit",
    minute: "2-digit",
  });

export default function AdminPage() {
  const { sesi, logout } = useSesi();

  const [berita, setBerita] = useState<Berita[]>([]);
  const [antrean, setAntrean] = useState<Antrean | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState<string | null>(null);

  const [form, setForm] = useState(KOSONG);
  const [mengirim, setMengirim] = useState(false);
  const [dipantau, setDipantau] = useState<Dipantau[]>([]);

  const [cari, setCari] = useState("");
  const [hanyaAdmin, setHanyaAdmin] = useState(false);
  const [editId, setEditId] = useState<string | null>(null);
  const [sibuk, setSibuk] = useState<string | null>(null);

  /* Penjagaan akses (login wajib + peran cukup) sudah dipindah ke
   * app/admin/layout.tsx (Server Component, dijalankan sebelum halaman ini
   * dikirim ke browser), komponen ini tidak lagi perlu redirect atau blok
   * "Memeriksa sesi…" sendiri, dan `sesi` di sini SELALU ada (layout sudah
   * menjaminnya sebelum children ini dirender).
   *
   * Pemuatan data punya SATU jalur saja: efek di bawah. Menyegarkan
   * dilakukan dengan menaikkan `versi`, bukan dengan memanggil fungsi
   * pengambil data dari tempat lain.
   *
   * Bentuk ini dipilih setelah pola yang lebih lugas (satu useCallback
   * pengambil data yang dipanggil dari efek maupun tombol) ditolak aturan
   * lint `react-hooks/set-state-in-effect`, memanggil setState langsung di
   * badan efek memicu render berantai. Dengan penanda versi, efeknya tetap
   * satu-satunya yang menulis state, dan pemanggil cuma menaikkan angka. */
  const [versi, setVersi] = useState(0);
  const segarkan = useCallback(() => setVersi((v) => v + 1), []);

  useEffect(() => {
    let batal = false;

    const jalan = async () => {
      try {
        const [daftar, antre] = await Promise.all([
          ambilBeritaSegar(),
          ambilAntrean(),
        ]);
        if (batal) return;
        setBerita(daftar);
        setAntrean(antre);
        setGalat(null);
      } catch (e) {
        if (batal) return;
        // 401: sesi habis di tengah pemakaian (cookie kedaluwarsa/dihapus
        // dari luar), logout() menghapus cookie sisi klien dan mengarahkan
        // ke /masuk. 403 (peran cukup untuk halaman ini tapi bukan untuk
        // endpoint tertentu) TIDAK memicu logout, hanya tampil sebagai galat.
        if (e instanceof GalatApi && e.status === 401) {
          void logout();
          return;
        }
        setGalat(e instanceof Error ? e.message : String(e));
      } finally {
        if (!batal) setMemuat(false);
      }
    };

    void jalan();
    return () => {
      batal = true;
    };
  }, [versi, logout]);

  /* ------------------------------------------------------------------ */
  /* Polling status pemrosesan AI                                        */
  /*                                                                     */
  /* Dijalankan lewat satu interval untuk SEMUA berita yang dipantau,    */
  /* bukan satu interval per berita: admin bisa mengantre beberapa       */
  /* sekaligus, dan interval bertumpuk membuat jumlah permintaan naik    */
  /* berlipat tanpa disadari.                                            */
  /* ------------------------------------------------------------------ */
  // Kunci dependensi berupa DAFTAR ID yang masih menunggu, bukan seluruh
  // array `dipantau`. Kalau memakai arraynya, interval dibongkar-pasang tiap
  // kali polling menulis state, jadi jeda 4 detiknya tidak pernah benar-benar
  // utuh. Dengan kunci ini, interval hanya dibuat ulang saat himpunan yang
  // ditunggu memang berubah.
  const idMenunggu = dipantau
    .filter((d) => d.status === "menunggu")
    .map((d) => d.id)
    .join(",");

  useEffect(() => {
    if (!idMenunggu) return;
    const ids = idMenunggu.split(",").map(Number);

    const timer = setInterval(async () => {
      const hasil = await Promise.all(
        ids.map(async (id) => {
          try {
            return await statusProses(id);
          } catch {
            return null;
          }
        }),
      );

      let adaYangSelesai = false;
      setDipantau((sebelum) =>
        sebelum.map((d) => {
          const h = hasil.find((x) => x?.id === d.id);
          if (!h || h.status_ai === d.status) return d;
          if (h.selesai) adaYangSelesai = true;
          return { ...d, status: h.status_ai, catatan: h.catatan_status };
        }),
      );

      // Daftar & antrean baru ditarik ulang ketika ada yang benar-benar
      // selesai, bukan tiap detak, memuat 300 berita tiap 4 detik hanya untuk
      // menemukan tidak ada yang berubah adalah pemborosan yang terasa di
      // perangkat lambat.
      if (adaYangSelesai) segarkan();
    }, JEDA_POLL_MS);

    return () => clearInterval(timer);
  }, [idMenunggu, segarkan]);

  const statistik = useMemo(() => {
    const dariAdmin = berita.filter((b) => b.asal_input === "admin_input");
    const dikoreksi = berita.filter(prediksiAiBerbeda);
    return {
      total: berita.length,
      admin: dariAdmin.length,
      menunggu: antrean?.per_status.menunggu ?? 0,
      gagal: antrean?.per_status.gagal ?? 0,
      dikoreksi: dikoreksi.length,
    };
  }, [berita, antrean]);

  const tampil = useMemo(() => {
    const q = cari.trim().toLowerCase();
    return berita
      .filter((b) => (hanyaAdmin ? b.asal_input === "admin_input" : true))
      .filter(
        (b) =>
          !q ||
          b.judul.toLowerCase().includes(q) ||
          b.nama_media.toLowerCase().includes(q),
      );
  }, [berita, cari, hanyaAdmin]);

  // Narrowing tipe saja: app/admin/layout.tsx (Server Component) sudah
  // menjamin ada sesi sah dengan peran pengelola/admin sebelum halaman ini
  // pernah dirender, jadi baris ini semestinya tidak pernah benar-benar
  // tereksekusi.
  if (!sesi) return null;

  const set = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) =>
    setForm((f) => ({ ...f, [k]: v }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMengirim(true);
    setGalat(null);
    try {
      const hasil = await tambahApi({
        judul: form.judul,
        teks: form.teks,
        nama_media: form.media,
        tier: form.tier,
        url: form.url.trim() || null,
        tanggal_terbit: form.tanggal || null,
        negara_kode: form.negara,
        negara_terlibat: form.terlibat,
        klasifikasi_operasi: form.klasifikasiOperasi,
        bentuk: form.bentuk,
      });
      setDipantau((d) => [
        {
          id: hasil.id,
          judul: form.judul,
          status: hasil.status_ai,
          catatan: hasil.catatan_status,
          sejak: jamSekarang(),
        },
        ...d,
      ]);
      setForm({ ...KOSONG, tanggal: form.tanggal });
      segarkan();
    } catch (e) {
      setGalat(e instanceof Error ? e.message : String(e));
    } finally {
      setMengirim(false);
    }
  };

  const aksi = async (id: string, fn: () => Promise<unknown>) => {
    setSibuk(id);
    setGalat(null);
    try {
      await fn();
      segarkan();
    } catch (e) {
      setGalat(e instanceof Error ? e.message : String(e));
    } finally {
      setSibuk(null);
    }
  };

  const prosesUlang = (id: number | string, judul: string) =>
    aksi(String(id), async () => {
      const h = await prosesUlangApi(id);
      setDipantau((d) => [
        {
          id: h.id,
          judul,
          status: h.status_ai,
          catatan: h.catatan_status,
          sejak: jamSekarang(),
        },
        ...d.filter((x) => x.id !== h.id),
      ]);
    });

  return (
    <main className="flex flex-col gap-4 sm:gap-6">
      {/* Kepala panel */}
      <div className="neu flex flex-wrap items-center gap-4 p-4 sm:p-5">
        <div className="min-w-0">
          <p className="label-xs">Panel Admin</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight">
            Kelola Berita &amp; Antrean AI
          </h1>
          <p className="mt-1 text-xs text-[var(--ink-soft)]">
            Masuk sebagai <strong>{sesi.username}</strong> (
            {sesi.role === "admin" ? "Admin" : "Pengelola"})
          </p>
        </div>
        <div className="ml-auto flex items-center gap-2">
          <button
            type="button"
            onClick={segarkan}
            className="neu-flat neu-press cursor-pointer rounded-full px-4 py-2 text-xs font-medium text-[var(--ink-soft)]"
          >
            Muat ulang
          </button>
          <button
            type="button"
            onClick={() => void logout()}
            className="neu-flat neu-press cursor-pointer rounded-full px-4 py-2 text-xs font-medium text-[#c0392b]"
          >
            Keluar
          </button>
        </div>
      </div>

      {galat && (
        <div className="neu-in rounded-xl px-4 py-3 text-xs leading-relaxed text-[#c0392b]">
          {galat}
        </div>
      )}

      {/* Angka ringkas */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5 sm:gap-3">
        <Stat label="Berita tampil" value={statistik.total} sub="lolos filter AI" />
        <Stat label="Input manual" value={statistik.admin} sub="asal_input admin" />
        <Stat label="Menunggu AI" value={statistik.menunggu} sub="dalam antrean" />
        <Stat label="Gagal" value={statistik.gagal} sub="perlu ditinjau" />
        <Stat
          label="Label dikoreksi"
          value={statistik.dikoreksi}
          sub="beda dari prediksi AI"
        />
      </div>

      <div className="grid gap-4 sm:gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        {/* ---------------------------------------------------- Form ---- */}
        <Card>
          <SectionTitle
            title="Tambah berita"
            hint="Teks yang dimasukkan diproses pipeline AI yang sama dengan crawler, tanpa mode manual terpisah."
          />
          <form onSubmit={submit} className="flex flex-col gap-4">
            <label className="flex flex-col gap-1.5">
              <span className="label-xs">Judul berita</span>
              <input
                value={form.judul}
                onChange={(e) => set("judul", e.target.value)}
                required
                minLength={5}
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
                <span className="label-xs">Negara pelaku</span>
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

            <div className="flex flex-col gap-1.5">
              <span className="label-xs">Negara lain yang terlibat</span>
              <div className="neu-in flex flex-wrap gap-1.5 p-2.5">
                {NEGARA.filter((n) => n.kode !== form.negara).map((n) => {
                  const aktif = form.terlibat.includes(n.kode);
                  return (
                    <button
                      key={n.kode}
                      type="button"
                      title={n.konteks}
                      data-active={aktif ? "true" : "false"}
                      onClick={() =>
                        set(
                          "terlibat",
                          aktif
                            ? form.terlibat.filter((k) => k !== n.kode)
                            : [...form.terlibat, n.kode],
                        )
                      }
                      className="neu-flat neu-press cursor-pointer rounded-full px-3 py-1 text-[15px] font-medium text-[var(--ink-soft)] data-[active=true]:font-semibold data-[active=true]:text-[var(--accent-text)]"
                    >
                      {n.nama}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5">
                <span className="label-xs">Klasifikasi (label acuan)</span>
                <select
                  value={form.klasifikasiOperasi}
                  onChange={(e) =>
                    set(
                      "klasifikasiOperasi",
                      e.target.value as Matra | KategoriTambahan,
                    )
                  }
                  className="neu-in px-4 py-2.5 text-sm outline-none"
                >
                  <optgroup label="Matra">
                    {MATRA_LIST.map((m) => (
                      <option key={m} value={m}>
                        {LABEL_MATRA[m]}
                      </option>
                    ))}
                  </optgroup>
                  <optgroup label="Kategori Tambahan (bukan matra)">
                    {KATEGORI_TAMBAHAN_LIST.map((k) => (
                      <option key={k} value={k}>
                        {LABEL_KATEGORI_TAMBAHAN[k]}
                      </option>
                    ))}
                  </optgroup>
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
                      {LABEL_BENTUK[b]}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="flex flex-col gap-1.5">
              <span className="label-xs">
                Teks berita ({form.teks.length} karakter, minimal 50)
              </span>
              <textarea
                value={form.teks}
                onChange={(e) => set("teks", e.target.value)}
                required
                minLength={50}
                rows={8}
                className="neu-in scroll-slim resize-y px-4 py-3 text-sm leading-relaxed outline-none"
                placeholder="Tempelkan isi berita di sini. Teks inilah yang dikirim ke pipeline AI untuk diekstrak menjadi 5W1H, ringkasan inti, dan klasifikasi."
              />
            </label>

            <button
              type="submit"
              disabled={mengirim}
              className="neu-flat neu-press cursor-pointer rounded-full px-5 py-3 text-sm font-semibold text-[var(--accent-text)] disabled:opacity-60"
            >
              {mengirim ? "Menyimpan…" : "Simpan & antre ke pipeline AI"}
            </button>

            <p className="text-[15px] leading-relaxed text-[var(--ink-faint)]">
              Berita tersimpan lebih dulu, lalu diproses di latar belakang
              (~1 menit per artikel). Halaman ini boleh ditutup, prosesnya
              tetap berjalan di server dan hasilnya muncul saat panel dibuka
              lagi.
            </p>
          </form>
        </Card>

        {/* -------------------------------------- Pemrosesan & antrean ---- */}
        <div className="flex flex-col gap-4 sm:gap-6">
          {dipantau.length > 0 && (
            <Card className="rise">
              <SectionTitle
                title="Sedang diproses"
                hint="Status ditarik ulang tiap beberapa detik sampai selesai."
                right={
                  <button
                    type="button"
                    onClick={() =>
                      setDipantau((d) => d.filter((x) => x.status === "menunggu"))
                    }
                    className="neu-flat neu-press cursor-pointer rounded-full px-3 py-1.5 text-[15px] font-medium text-[var(--ink-soft)]"
                  >
                    Bersihkan
                  </button>
                }
              />
              <ul className="flex flex-col gap-2.5">
                {dipantau.map((d) => (
                  <li key={d.id} className="neu-flat rounded-[18px] p-3.5">
                    <p className="text-[17px] leading-snug font-medium">
                      {d.judul}
                    </p>
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <StatusPill status={d.status} />
                      <Tag>diantre {d.sejak}</Tag>
                      {d.status === "gagal" && (
                        <button
                          type="button"
                          onClick={() => void prosesUlang(d.id, d.judul)}
                          disabled={sibuk === String(d.id)}
                          className="neu-flat neu-press ml-auto cursor-pointer rounded-full px-3 py-1.5 text-[15px] font-medium text-[var(--accent-text)] disabled:opacity-60"
                        >
                          Coba lagi
                        </button>
                      )}
                    </div>
                    {d.catatan && (
                      <p className="neu-in mt-2.5 px-3 py-2 text-[15px] leading-relaxed break-words text-[var(--ink-soft)]">
                        {d.catatan}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            </Card>
          )}

          <Card>
            <SectionTitle
              title="Antrean pemrosesan"
              hint="Berita yang belum atau gagal diproses AI, beserta sebabnya."
              right={
                <span className="neu-in rounded-full px-3 py-1 text-[15px] font-semibold tabular-nums">
                  {antrean?.item.length ?? 0}
                </span>
              }
            />
            {memuat ? (
              <div className="neu-in flex h-24 items-center justify-center text-xs text-[var(--ink-soft)]">
                Memuat…
              </div>
            ) : !antrean || antrean.item.length === 0 ? (
              <div className="neu-in flex h-24 items-center justify-center px-6 text-center text-xs text-[var(--ink-soft)]">
                Antrean kosong, seluruh berita sudah selesai diproses.
              </div>
            ) : (
              <ul className="flex flex-col gap-2.5">
                {antrean.item.map((it) => (
                  <li key={it.id} className="neu-flat rounded-[18px] p-3.5">
                    <p className="text-[17px] leading-snug font-medium">
                      {it.judul}
                    </p>
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <StatusPill status={it.status_ai} />
                      {it.nama_media && <Tag>{it.nama_media}</Tag>}
                      <Tag>
                        {it.asal_input === "admin_input" ? "input admin" : "crawler"}
                      </Tag>
                      <button
                        type="button"
                        onClick={() => void prosesUlang(it.id, it.judul)}
                        disabled={sibuk === String(it.id)}
                        className="neu-flat neu-press ml-auto cursor-pointer rounded-full px-3 py-1.5 text-[15px] font-medium text-[var(--accent-text)] disabled:opacity-60"
                      >
                        {sibuk === String(it.id) ? "…" : "Proses ulang"}
                      </button>
                    </div>
                    {it.catatan_status && (
                      <p className="neu-in mt-2.5 px-3 py-2 text-[15px] leading-relaxed break-words text-[var(--ink-soft)]">
                        {it.catatan_status}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>

      {/* -------------------------------------------- Kelola berita ---- */}
      <Card>
        <SectionTitle
          title="Kelola berita"
          hint="Koreksi klasifikasi berlaku untuk berita crawler juga. Prediksi AI tetap tersimpan sebagai pembanding."
          right={
            <span className="neu-in rounded-full px-3 py-1 text-[15px] font-semibold tabular-nums">
              {tampil.length}
            </span>
          }
        />

        <div className="mb-4 flex flex-wrap items-center gap-2">
          <input
            value={cari}
            onChange={(e) => setCari(e.target.value)}
            placeholder="Cari judul atau media…"
            className="neu-in min-w-0 flex-1 px-4 py-2 text-sm outline-none"
          />
          <button
            type="button"
            data-active={hanyaAdmin ? "true" : "false"}
            onClick={() => setHanyaAdmin((v) => !v)}
            className="neu-flat neu-press cursor-pointer rounded-full px-3.5 py-2 text-xs font-medium text-[var(--ink-soft)] data-[active=true]:font-semibold data-[active=true]:text-[var(--accent-text)]"
          >
            Hanya input admin
          </button>
        </div>

        {memuat ? (
          <div className="neu-in flex h-32 items-center justify-center text-xs text-[var(--ink-soft)]">
            Memuat berita…
          </div>
        ) : tampil.length === 0 ? (
          <div className="neu-in flex h-32 items-center justify-center px-6 text-center text-xs text-[var(--ink-soft)]">
            Tidak ada berita yang cocok.
          </div>
        ) : (
          <ul className="flex flex-col gap-3">
            {tampil.map((b) => (
              <BarisBerita
                key={b.id}
                berita={b}
                sedangDisunting={editId === b.id}
                sibuk={sibuk === b.id}
                onSunting={() => setEditId(editId === b.id ? null : b.id)}
                onSimpan={(patch) =>
                  aksi(b.id, async () => {
                    await suntingApi(b.id, patch);
                    setEditId(null);
                  })
                }
                onHapus={() => aksi(b.id, () => hapusApi(b.id))}
                onProsesUlang={() => void prosesUlang(b.id, b.judul)}
                bisaHapus={sesi.role === "admin"}
              />
            ))}
          </ul>
        )}
      </Card>
    </main>
  );
}

/* ------------------------------------------------------------------------ */

function StatusPill({ status }: { status: string }) {
  const warna =
    status === "gagal"
      ? "#c0392b"
      : status === "selesai"
        ? "var(--accent)"
        : "#c07a22";
  return (
    <span
      className="neu-in inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[15px] font-semibold"
      style={{ color: warna }}
    >
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ background: warna }}
      />
      {status}
    </span>
  );
}

interface BarisProps {
  berita: Berita;
  sedangDisunting: boolean;
  sibuk: boolean;
  onSunting: () => void;
  onSimpan: (patch: {
    judul?: string;
    klasifikasi_operasi?: string;
    bentuk?: string;
    negara_kode?: string;
  }) => void;
  onHapus: () => void;
  onProsesUlang: () => void;
  /** Hanya peran admin yang boleh hapus permanen (butuh_peran("admin") di
   * backend, backend/app/routers/admin.py). Tombol disembunyikan untuk
   * pengelola supaya tidak ada tombol yang pasti akan ditolak backend. */
  bisaHapus: boolean;
}

function BarisBerita({
  berita: b,
  sedangDisunting,
  sibuk,
  onSunting,
  onSimpan,
  onHapus,
  onProsesUlang,
  bisaHapus,
}: BarisProps) {
  // State form penyuntingan dipegang lokal per baris, lalu dikirim sekali saat
  // "Simpan" ditekan. Versi sebelumnya menyimpan tiap perubahan pada onBlur/
  // onChange, dengan backend sungguhan itu berarti satu permintaan PATCH tiap
  // kali fokus berpindah, dan tidak ada cara membatalkan perubahan.
  const [draf, setDraf] = useState({
    judul: b.judul,
    klasifikasiOperasi: (b.matra ?? b.kategori_tambahan) as string,
    bentuk: b.bentuk as string,
    negara_kode: b.negara_kode,
  });

  const adminInput = b.asal_input === "admin_input";
  const dikoreksi = prediksiAiBerbeda(b);

  if (sedangDisunting) {
    return (
      <li className="neu-flat rounded-[18px] p-4">
        <div className="flex flex-col gap-3">
          <label className="flex flex-col gap-1.5">
            <span className="label-xs">Judul</span>
            <input
              value={draf.judul}
              onChange={(e) => setDraf({ ...draf, judul: e.target.value })}
              className="neu-in w-full px-3 py-2 text-sm outline-none"
            />
          </label>

          <div className="grid gap-3 sm:grid-cols-3">
            <label className="flex flex-col gap-1.5">
              <span className="label-xs">Klasifikasi</span>
              <select
                value={draf.klasifikasiOperasi}
                onChange={(e) =>
                  setDraf({ ...draf, klasifikasiOperasi: e.target.value })
                }
                className="neu-in px-3 py-2 text-xs outline-none"
              >
                <optgroup label="Matra">
                  {MATRA_LIST.map((m) => (
                    <option key={m} value={m}>
                      {LABEL_MATRA[m]}
                    </option>
                  ))}
                </optgroup>
                <optgroup label="Kategori Tambahan (bukan matra)">
                  {KATEGORI_TAMBAHAN_LIST.map((k) => (
                    <option key={k} value={k}>
                      {LABEL_KATEGORI_TAMBAHAN[k]}
                    </option>
                  ))}
                </optgroup>
              </select>
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="label-xs">Bentuk</span>
              <select
                value={draf.bentuk}
                onChange={(e) => setDraf({ ...draf, bentuk: e.target.value })}
                className="neu-in px-3 py-2 text-xs outline-none"
              >
                {BENTUK_LIST.map((x) => (
                  <option key={x} value={x}>
                    {LABEL_BENTUK[x]}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="label-xs">Negara pelaku</span>
              <select
                value={draf.negara_kode}
                onChange={(e) =>
                  setDraf({ ...draf, negara_kode: e.target.value })
                }
                className="neu-in px-3 py-2 text-xs outline-none"
              >
                {NEGARA.map((n) => (
                  <option key={n.kode} value={n.kode}>
                    {n.nama}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={sibuk}
              onClick={() =>
                onSimpan({
                  judul: draf.judul,
                  klasifikasi_operasi: draf.klasifikasiOperasi,
                  bentuk: draf.bentuk,
                  negara_kode: draf.negara_kode,
                })
              }
              className="neu-flat neu-press cursor-pointer rounded-full px-4 py-2 text-xs font-semibold text-[var(--accent-text)] disabled:opacity-60"
            >
              {sibuk ? "Menyimpan…" : "Simpan perubahan"}
            </button>
            <button
              type="button"
              onClick={onSunting}
              className="neu-flat neu-press cursor-pointer rounded-full px-4 py-2 text-xs font-medium text-[var(--ink-soft)]"
            >
              Batal
            </button>
          </div>
        </div>
      </li>
    );
  }

  return (
    <li className="neu-flat rounded-[18px] p-4">
      <p className="text-sm leading-snug font-medium">{b.judul}</p>
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        <Tag>{negaraByKode(b.negara_kode).nama}</Tag>
        <Tag>{labelKlasifikasiOperasi(b)}</Tag>
        <Tag>{LABEL_BENTUK[b.bentuk]}</Tag>
        <Tag>{b.nama_media}</Tag>
        <Tag>{b.tanggal_terbit}</Tag>
        {adminInput && (
          <span className="neu-in rounded-full px-2.5 py-1 text-[15px] font-semibold text-[var(--amber-text)]">
            input admin
          </span>
        )}
        {dikoreksi && (
          <span
            title="Label ini berbeda dari prediksi AI; pasangannya dipakai menyusun confusion matrix."
            className="neu-in rounded-full px-2.5 py-1 text-[15px] font-semibold text-[var(--accent-text)]"
          >
            AI menduga {labelPrediksiAsli(b)}
          </span>
        )}

        <div className="ml-auto flex gap-2">
          <button
            type="button"
            onClick={onProsesUlang}
            disabled={sibuk}
            className="neu-flat neu-press cursor-pointer rounded-full px-3 py-1.5 text-[15px] font-medium text-[var(--ink-soft)] disabled:opacity-60"
          >
            Proses ulang
          </button>
          <button
            type="button"
            onClick={onSunting}
            className="neu-flat neu-press cursor-pointer rounded-full px-3 py-1.5 text-[15px] font-medium text-[var(--ink-soft)]"
          >
            Sunting
          </button>
          {adminInput && bisaHapus && (
            <button
              type="button"
              disabled={sibuk}
              onClick={() => {
                if (confirm(`Hapus berita "${b.judul}"?`)) onHapus();
              }}
              className="neu-flat neu-press cursor-pointer rounded-full px-3 py-1.5 text-[15px] font-medium text-[#c0392b] disabled:opacity-60"
            >
              Hapus
            </button>
          )}
        </div>
      </div>
    </li>
  );
}
