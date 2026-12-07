"use client";

import { useEffect, useMemo, useState } from "react";
import { TrenNegaraChart } from "@/components/ChartsLazy";
import DaftarBeritaMingguan from "@/components/DaftarBeritaMingguan";
import { Card, Pill, SectionTitle } from "@/components/ui";
import {
  BATAS_BERITA_PERIODE,
  type BeritaPeriode,
  MINGGU_TREN_BAWAAN,
  ambilBeritaPeriode,
  ambilLaporanMingguan,
  ambilRiwayatMingguan,
} from "@/lib/api-client";
import {
  KATEGORI_TAMBAHAN_LIST,
  LABEL_KATEGORI_TAMBAHAN,
  LABEL_MATRA,
  MATRA_LIST,
} from "@/lib/mock-data";
import { soroti } from "@/lib/soroti";
import type {
  Berita,
  KategoriTambahan,
  LaporanMatra,
  LaporanMingguan,
  LaporanMingguanRingkas,
  Matra,
  Peran,
  TrenNegara,
} from "@/lib/types";

/** Identitas tetap untuk "belum ada berita", supaya useMemo yang bergantung
 * pada daftar berita tidak terhitung ulang tiap render selama memuat. */
const BERITA_KOSONG: Berita[] = [];

/** Label gabungan matra + kategori tambahan, untuk satu pemilih "cakupan"
 * yang menampung keduanya (lihat komentar `cakupanDipilih` di bawah). */
const LABEL_CAKUPAN: Record<Matra | KategoriTambahan, string> = {
  ...LABEL_MATRA,
  ...LABEL_KATEGORI_TAMBAHAN,
};

/** Ambang panjang simpulan sebelum dipotong dengan tombol "Selengkapnya".
 * Validator AI sudah membatasi 2.000 karakter (validasi.py), jadi ini murni
 * soal proporsi kartu, bukan penjaga kegagalan model. */
const AMBANG_SIMPULAN_PANJANG = 620;

function formatPeriode(mulai: string, selesai: string): string {
  const a = new Date(mulai);
  const b = new Date(selesai);
  const opsi: Intl.DateTimeFormatOptions = { day: "2-digit", month: "short" };
  // Tanda hubung biasa, bukan en-dash: rentang tanggal di FilterBar.tsx dan
  // di sini harus terbaca sama, dan proyek ini menghindari em/en dash.
  return `${a.toLocaleDateString("id-ID", opsi)} - ${b.toLocaleDateString("id-ID", { ...opsi, year: "numeric" })}`;
}

/**
 * Panel monitoring mingguan: satu kartu gabungan (simpulan, saran, tren,
 * ranking alutsista) plus satu kartu daftar berita minggu ini. Sejak
 * perombakan rute 1 September 2026, ini ISI halaman Monitoring (app/page.tsx)
 * sendiri, bukan lagi ditempatkan di atas FilterBar sebuah dashboard
 * gabungan.
 *
 * Dua kartu "Monitoring Mingguan" dan "Tren dan Peringkat" yang dulu
 * terpisah kini DIGABUNG jadi satu kartu (rapat dadakan 1 September 2026):
 * pemilih matra sejak awal menggerakkan KEDUANYA sekaligus, tapi karena
 * tampil sebagai dua kartu terpisah, pengguna bisa tidak sadar tren di
 * kartu kedua ikut berubah saat memilih matra di kartu pertama. Kartu
 * "Berita minggu ini" adalah tambahan baru, ikut pemilih matra yang sama.
 *
 * `laporanMingguan`/`trenNegara`/`beritaMinggu` diterima sebagai PROPS dari
 * app/page.tsx (Server Component), bukan lagi lewat context useToko(),
 * halaman Monitoring dan halaman /peta-berita sekarang mengambil datanya
 * masing-masing, tidak lagi berbagi satu context data curah di root
 * layout. Arsip minggu lalu tetap di-fetch di sini secara client-side
 * karena sifatnya interaktif (dipilih pengguna), mengikuti pola yang sama
 * dengan app/admin/page.tsx.
 *
 * `peran`: peran pengguna yang sedang login (dari app/page.tsx lewat
 * ambilSesiServer()), dipakai HANYA untuk menampilkan/menyembunyikan
 * tombol "Unduh Word" (pengelola/admin saja, lihat SectionTitle di bawah).
 * Backend sendiri yang menegakkan pembatasannya (403 untuk peran lain) --
 * ini cuma gerbang tampilan, bukan satu-satunya lapis keamanan.
 */
export default function PanelMingguan({
  laporanMingguan,
  trenNegara,
  beritaMinggu,
  jumlahBeritaMinggu,
  peran,
}: {
  laporanMingguan: LaporanMingguan | null;
  trenNegara: TrenNegara | null;
  beritaMinggu: Berita[];
  /** Jumlah berita TERSIMPAN untuk minggu terbaru (bisa lebih besar dari
   * beritaMinggu.length kalau kena batas muat). */
  jumlahBeritaMinggu: number;
  peran: Peran | null;
}) {
  const [riwayat, setRiwayat] = useState<LaporanMingguanRingkas[]>([]);
  const [periodeDipilih, setPeriodeDipilih] = useState<string>("");
  const [negaraDipilih, setNegaraDipilih] = useState<string>("");
  // "" berarti Keseluruhan (roll-up dari SEMUA matra + kategori tambahan),
  // dipakai kartu gabungan (simpulan + saran + ranking alutsista) DAN kartu
  // "Berita minggu ini", satu pilihan untuk ketiganya. Menampung matra ATAU
  // kategori tambahan (bukan hanya matra): keduanya saling eksklusif per
  // berita, jadi satu pemilih gabungan cukup, tidak perlu dua state.
  const [cakupanDipilih, setCakupanDipilih] = useState<Matra | KategoriTambahan | "">(
    "",
  );
  const [terbuka, setTerbuka] = useState(false);
  // null berarti "belum ada hasil arsip untuk periodeDipilih saat ini",
  // beda dari string kosong (= minggu terbaru, tidak butuh fetch sama sekali).
  const [laporanArsip, setLaporanArsip] = useState<LaporanMingguan | null>(null);
  // Turunan, bukan state sendiri: "sedang memuat" persis berarti periode yang
  // dipilih belum punya hasil arsip yang cocok tersimpan.
  const memuat = periodeDipilih !== "" && laporanArsip?.periode_mulai !== periodeDipilih;

  // Berita periode arsip yang dipilih, dimuat dari backend per rentang tanggal
  // (bukan disaring dari daftar minggu terbaru). `periode` ikut disimpan untuk
  // membedakan hasil periode yang sedang dipilih dari sisa pilihan sebelumnya.
  const [beritaArsip, setBeritaArsip] = useState<
    ({ periode: string } & BeritaPeriode) | null
  >(null);
  const [galatBeritaArsip, setGalatBeritaArsip] = useState<string | null>(null);
  const periodeSelesaiDipilih = riwayat.find(
    (r) => r.periode_mulai === periodeDipilih,
  )?.periode_selesai;

  useEffect(() => {
    let batal = false;
    ambilRiwayatMingguan().then((data) => {
      if (!batal) setRiwayat(data);
    });
    return () => {
      batal = true;
    };
  }, []);

  useEffect(() => {
    if (!periodeDipilih || !periodeSelesaiDipilih) return;
    let batal = false;

    const jalan = async () => {
      try {
        const data = await ambilBeritaPeriode(periodeDipilih, periodeSelesaiDipilih);
        if (batal) return;
        setGalatBeritaArsip(null);
        setBeritaArsip({ periode: periodeDipilih, ...data });
      } catch (e) {
        if (!batal) setGalatBeritaArsip(e instanceof Error ? e.message : String(e));
      }
    };

    void jalan();
    return () => {
      batal = true;
    };
  }, [periodeDipilih, periodeSelesaiDipilih]);

  // Daftar yang tampil di kartu "Berita": minggu terbaru dari server, atau
  // hasil muat periode arsip yang dipilih (kosong selagi menunggu).
  const beritaArsipSiap = periodeDipilih !== "" && beritaArsip?.periode === periodeDipilih;
  const memuatBerita = periodeDipilih !== "" && !beritaArsipSiap && !galatBeritaArsip;
  const beritaPeriode = periodeDipilih
    ? beritaArsipSiap
      ? beritaArsip.berita
      : BERITA_KOSONG
    : beritaMinggu;
  const jumlahTersimpan = periodeDipilih
    ? beritaArsipSiap
      ? beritaArsip.jumlah
      : null
    : jumlahBeritaMinggu;
  const periodeMulaiBerita = periodeDipilih || (laporanMingguan?.periode_mulai ?? "");
  const periodeSelesaiBerita =
    (periodeDipilih ? periodeSelesaiDipilih : laporanMingguan?.periode_selesai) ?? "";

  useEffect(() => {
    if (!periodeDipilih) return;
    let batal = false;

    const jalan = async () => {
      const data = await ambilLaporanMingguan(periodeDipilih);
      if (!batal) setLaporanArsip(data);
    };

    void jalan();
    return () => {
      batal = true;
    };
  }, [periodeDipilih]);

  // beritaMatra dihitung SEBELUM early return supaya urutan Hooks tetap
  // konsisten antar-render (aturan React), early return !laporanMingguan
  // di bawah tidak boleh berada sebelum useMemo ini.
  const beritaMatra = useMemo(
    () =>
      cakupanDipilih
        ? beritaPeriode.filter((b) => (b.matra ?? b.kategori_tambahan) === cakupanDipilih)
        : beritaPeriode,
    [beritaPeriode, cakupanDipilih],
  );

  if (!laporanMingguan) {
    return (
      <Card>
        <SectionTitle
          title="Monitoring Mingguan"
          hint="Alutsista terpopuler dan simpulan AI, diperbarui tiap Senin"
        />
        <p className="text-xs text-[var(--ink-soft)]">
          Belum ada laporan mingguan. Laporan pertama muncul setelah job
          terjadwal Senin pertama berjalan.
        </p>
      </Card>
    );
  }

  const laporan = (periodeDipilih ? laporanArsip : laporanMingguan) ?? laporanMingguan;

  // Cakupan yang sedang ditampilkan: roll-up keseluruhan (cakupanDipilih
  // ""), atau satu entri dari laporan.per_matra ATAU laporan.per_kategori_
  // tambahan (saling eksklusif, jadi cukup coba salah satu yang ketemu).
  // `cakupan` undefined berarti arsip dari SEBELUM fitur per-kategori ada
  // (kedua dict kosong), beda dari "gagal" (kategori itu ADA tapi
  // sintesisnya gagal) atau "tidak ada berita" (kategori itu ADA, nol
  // berita), keduanya sudah tersimpan apa adanya dan tidak butuh state
  // kosong terpisah.
  const cakupan: LaporanMatra | undefined = cakupanDipilih
    ? (laporan.per_matra?.[cakupanDipilih as Matra] ??
      laporan.per_kategori_tambahan?.[cakupanDipilih as KategoriTambahan])
    : undefined;
  const arsipTanpaRincianMatra = cakupanDipilih !== "" && !cakupan;

  const ringkasanTampil = cakupanDipilih ? (cakupan?.ringkasan_ai ?? null) : laporan.ringkasan_ai;
  const saranTampil = cakupanDipilih ? (cakupan?.saran_ai ?? null) : laporan.saran_ai;
  const statusTampil = cakupanDipilih ? (cakupan?.status ?? "gagal") : laporan.status;
  const catatanTampil = cakupanDipilih ? (cakupan?.catatan_status ?? null) : laporan.catatan_status;
  const jumlahBeritaTampil = cakupanDipilih ? (cakupan?.jumlah_berita ?? 0) : laporan.jumlah_berita;
  const topAlutsistaTampil = cakupanDipilih ? (cakupan?.top_alutsista ?? []) : laporan.top_alutsista;

  const maksAlutsista = Math.max(1, ...topAlutsistaTampil.map((a) => a.jumlah));
  const panjang = (ringkasanTampil?.length ?? 0) > AMBANG_SIMPULAN_PANJANG;
  // Nama-nama yang disorot di simpulan & saran: persis daftar top alutsista
  // cakupan yang sedang tampil (roll-up atau satu matra), bukan daftar lain
  // yang ditebak dari teks, lihat lib/soroti.tsx untuk alasannya.
  const namaAlutsistaTampil = topAlutsistaTampil.map((a) => a.nama);

  return (
    // Gap LEBIH RAPAT daripada gap antar-bagian besar di app/page.tsx (gap-4
    // sm:gap-6) dengan sengaja: kartu gabungan dan kartu "Berita minggu ini"
    // di sini satu kelompok yang dibaca berurutan, bukan dua bagian besar
    // yang berdiri sendiri.
    <div className="flex flex-col gap-3 sm:gap-4">
      <Card>
        <SectionTitle
          title="Monitoring Mingguan"
          hint={`Periode ${formatPeriode(laporan.periode_mulai, laporan.periode_selesai)} · ${jumlahBeritaTampil} berita relevan${cakupanDipilih ? ` (${LABEL_CAKUPAN[cakupanDipilih]})` : ""}`}
          right={
            riwayat.length > 1 && (
              <select
                value={periodeDipilih}
                onChange={(e) => {
                  setPeriodeDipilih(e.target.value);
                  // Simpulan periode baru selalu mulai terpotong; kalau tidak,
                  // memilih minggu lain sambil terbuka membuat kartu meloncat
                  // tinggi sebelum teksnya sempat berganti.
                  setTerbuka(false);
                  setGalatBeritaArsip(null);
                }}
                aria-label="Pilih periode laporan mingguan"
                className="neu-in cursor-pointer rounded-[10px] px-2.5 py-1.5 text-xs font-medium text-[var(--ink)]"
              >
                <option value="">Minggu terbaru</option>
                {riwayat
                  .filter((r) => r.periode_mulai !== laporanMingguan.periode_mulai)
                  .map((r) => (
                    <option key={r.periode_mulai} value={r.periode_mulai}>
                      {formatPeriode(r.periode_mulai, r.periode_selesai)}
                    </option>
                  ))}
              </select>
            )
          }
        />

        {/* Unduh PDF format Nota Dinas (kop, Kepada/Dari/Hal, lampiran Hasil
            Analisis Intelijen Teknologi Pertahanan per matra) untuk periode
            yang sedang tampil di kartu ini -- lewat /api/laporan-pdf,
            route khusus biner, BUKAN /api/teruskan yang memaksa body lewat
            .text() dan merusak isi PDF (lihat route.ts-nya). */}
        <div className="mb-3 flex flex-wrap gap-2">
          <a
            href={`/api/laporan-pdf/${laporan.periode_mulai}`}
            className="neu-flat inline-flex items-center gap-1.5 rounded-[10px] px-3 py-1.5 text-xs font-medium text-[var(--ink)] transition hover:brightness-105"
          >
            Unduh PDF (Nota Dinas)
          </a>
          {/* Word (.docx) draf isi lampiran, khusus pengelola/admin --
              untuk dikoreksi manual sebelum diedarkan (keputusan pengguna
              4 Oktober 2026: sekali unduh, TIDAK ada jalur unggah balik ke
              sistem). Tombol disembunyikan untuk peran pengguna; backend
              sendiri yang menegakkan 403 kalau tombol ini diakali. */}
          {(peran === "pengelola" || peran === "admin") && (
            <a
              href={`/api/laporan-docx/${laporan.periode_mulai}`}
              className="neu-flat inline-flex items-center gap-1.5 rounded-[10px] px-3 py-1.5 text-xs font-medium text-[var(--ink)] transition hover:brightness-105"
            >
              Unduh Word (draf, bisa diedit)
            </a>
          )}
        </div>

        {/* SATU pemilih cakupan untuk seluruh halaman: simpulan, saran,
            ranking alutsista, DAN kartu "Berita minggu ini" di bawah. Dulu
            simpulan dan ranking ada di dua kartu terpisah dan pemilih ini
            hanya kelihatan dimiliki kartu pertama, padahal sejak awal ia
            sudah menggerakkan keduanya. Kartunya digabung supaya
            cakupannya terbaca dari tata letak, bukan cuma dari kode (rapat
            dadakan 1 September 2026). Pill dipilih (bukan <select>) supaya
            konsisten dengan FilterBar.tsx yang memakai pola sama untuk
            matra.

            Matra dan Kategori Tambahan dipisah jadi DUA baris pill (bukan
            satu daftar rata): siber/lintas-matra/kebijakan-umum bukan
            matra TNI, dan menyamakannya dalam satu daftar mengulang
            kelemahan konseptual yang sedang diperbaiki. */}
        <div className="mb-4 flex flex-wrap gap-1.5">
          <Pill
            active={cakupanDipilih === ""}
            onClick={() => {
              setCakupanDipilih("");
              setTerbuka(false);
            }}
          >
            Keseluruhan
          </Pill>
          {MATRA_LIST.map((m) => (
            <Pill
              key={m}
              active={cakupanDipilih === m}
              onClick={() => {
                setCakupanDipilih(m);
                setTerbuka(false);
              }}
            >
              {LABEL_MATRA[m]}
            </Pill>
          ))}
        </div>
        <div className="mb-4 flex flex-wrap items-center gap-1.5">
          <span className="label-xs mr-1">Kategori Tambahan</span>
          {KATEGORI_TAMBAHAN_LIST.map((k) => (
            <Pill
              key={k}
              active={cakupanDipilih === k}
              onClick={() => {
                setCakupanDipilih(k);
                setTerbuka(false);
              }}
            >
              {LABEL_KATEGORI_TAMBAHAN[k]}
            </Pill>
          ))}
        </div>

        {/* Narasi dikelompokkan dengan narasi: simpulan di kiri (lebar
            terbatas agar tetap terbaca), saran di kanan. Data kuantitatif
            pindah ke bagian bawah, supaya tidak ada kolom 6 baris
            berdampingan dengan blok teks 40 baris. */}
        <div
          className="grid gap-4 sm:gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]"
          style={{ opacity: memuat ? 0.5 : 1, transition: "opacity 150ms" }}
        >
          <div>
            <p className="label-xs mb-2">Simpulan</p>
            {arsipTanpaRincianMatra ? (
              <p className="text-xs leading-relaxed text-[var(--ink-faint)]">
                Rincian per matra belum tersedia untuk periode arsip ini
                (dibuat sebelum fitur ini ada). Pilih &quot;Keseluruhan&quot;,
                atau lihat periode yang lebih baru.
              </p>
            ) : statusTampil === "gagal" ? (
              <p className="text-xs leading-relaxed text-[var(--ink-faint)]">
                Sintesis AI gagal untuk {cakupanDipilih ? "kategori ini" : "periode ini"}
                {catatanTampil ? `, ${catatanTampil}` : ""}.
                Angka dan peringkat di bawah tetap dihitung dari database.
              </p>
            ) : ringkasanTampil ? (
              <>
                <p
                  className="max-w-[65ch] text-xs leading-relaxed text-[var(--ink-soft)]"
                  style={
                    panjang && !terbuka
                      ? {
                          display: "-webkit-box",
                          WebkitLineClamp: 9,
                          WebkitBoxOrient: "vertical",
                          overflow: "hidden",
                        }
                      : undefined
                  }
                >
                  {soroti(ringkasanTampil, namaAlutsistaTampil)}
                </p>
                {panjang && (
                  <button
                    type="button"
                    onClick={() => setTerbuka((v) => !v)}
                    className="mt-1.5 cursor-pointer text-[15px] font-semibold text-[var(--accent-text)]"
                  >
                    {terbuka ? "Ringkas" : "Selengkapnya"}
                  </button>
                )}
                {/* Cakupan sintesis ditampilkan, bukan disimpan diam-diam.
                    Simpulan yang disusun dari 21 dari 99 berita terbaca
                    seolah mencakup semuanya kalau batasnya tidak disebut,
                    dan prinsip produk proyek ini menaruh kejujuran data di
                    atas kesan lengkap. */}
                {catatanTampil && (
                  // --ink-soft, bukan --ink-faint: ini keterangan cakupan data,
                  // bukan hiasan. Token paling pudar dipakai untuk hint yang
                  // boleh terlewat, dan batas cakupan sintesis tidak termasuk.
                  <p className="mt-2 text-[15px] leading-relaxed text-[var(--ink-soft)]">
                    {catatanTampil}.
                  </p>
                )}
              </>
            ) : (
              <p className="text-xs text-[var(--ink-faint)]">
                {catatanTampil ??
                  `Belum ada simpulan untuk ${cakupanDipilih ? "kategori ini" : "periode ini"}.`}
              </p>
            )}
          </div>

          <div>
            <p className="label-xs mb-2">Saran pemantauan</p>
            {saranTampil && saranTampil.length > 0 ? (
              <ul className="flex flex-col gap-1.5">
                {saranTampil.slice(0, 5).map((s, i) => (
                  <li
                    key={i}
                    className="flex items-start gap-1.5 text-[15px] leading-relaxed text-[var(--ink-soft)]"
                  >
                    <span aria-hidden className="mt-px text-[var(--accent-text)]">
                      ›
                    </span>
                    {soroti(s, namaAlutsistaTampil)}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[15px] text-[var(--ink-faint)]">
                Tidak ada saran untuk {cakupanDipilih ? "kategori ini" : "periode ini"}.
              </p>
            )}
          </div>
        </div>

        {/* Pembatas, bukan kartu baru: aturan satu-lapis di globals.css
            melarang .neu di dalam .neu hanya untuk pengelompokan. Sub-judul
            di bawah sengaja h3 (prop `sebagai`), bukan h2 kedua, karena ini
            masih SATU kartu. */}
        <div className="my-5 border-t border-[var(--shadow-dark)]/40" />

        <SectionTitle
          sebagai="h3"
          title="Tren dan Peringkat"
          hint={`Berita relevan per minggu, ${MINGGU_TREN_BAWAAN} minggu terakhir`}
          right={
            trenNegara &&
            trenNegara.negara.length > 0 && (
              <select
                value={negaraDipilih}
                onChange={(e) => setNegaraDipilih(e.target.value)}
                aria-label="Saring tren menurut negara"
                className="neu-in cursor-pointer rounded-[10px] px-2.5 py-1.5 text-xs font-medium text-[var(--ink)]"
              >
                <option value="">Semua negara</option>
                {trenNegara.negara.map((n) => (
                  <option key={n.kode} value={n.kode}>
                    {n.nama}
                  </option>
                ))}
              </select>
            )
          }
        />

        <div className="grid gap-5 sm:gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
          <div>
            {trenNegara && trenNegara.titik.length > 0 ? (
              <>
                <div className="mb-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-[15px] text-[var(--ink-faint)]">
                  <span className="flex items-center gap-1.5">
                    <span
                      aria-hidden
                      className="h-0.5 w-3 rounded-full"
                      style={{
                        background: "var(--accent)",
                        opacity: negaraDipilih ? 0.35 : 0.9,
                      }}
                    />
                    Semua negara
                  </span>
                  {negaraDipilih && (
                    <span className="flex items-center gap-1.5">
                      <span
                        aria-hidden
                        className="h-1.5 w-1.5 rounded-full"
                        style={{
                          background:
                            negaraDipilih === "IDN"
                              ? "var(--amber)"
                              : "var(--accent)",
                        }}
                      />
                      {trenNegara.negara.find((n) => n.kode === negaraDipilih)
                        ?.nama ?? negaraDipilih}
                    </span>
                  )}
                </div>
                <TrenNegaraChart
                  data={trenNegara.titik}
                  negaraDipilih={negaraDipilih || null}
                />
              </>
            ) : (
              <p className="text-xs text-[var(--ink-faint)]">
                Belum ada berita terproses pada rentang ini.
              </p>
            )}
          </div>

          <div>
            <p className="label-xs mb-2">
              Alutsista paling sering disebut
              {cakupanDipilih ? ` · ${LABEL_CAKUPAN[cakupanDipilih]}` : ""}
            </p>
            {topAlutsistaTampil.length === 0 ? (
              <p className="text-xs text-[var(--ink-faint)]">
                Tidak ada alutsista terdeteksi{" "}
                {cakupanDipilih ? "pada kategori ini" : ""} minggu ini.
              </p>
            ) : (
              <ul className="flex flex-col gap-2">
                {topAlutsistaTampil.slice(0, 6).map((a, i) => (
                  <li key={a.nama} className="flex items-center gap-2.5">
                    <span className="w-3 shrink-0 text-[15px] text-[var(--ink-faint)] tabular-nums">
                      {i + 1}
                    </span>
                    <span className="min-w-0 flex-1 truncate text-xs text-[var(--ink)]">
                      {a.nama}
                    </span>
                    {/* Batang pendek berdampingan dengan angkanya, TANPA alur
                        latar. Percobaan sebelumnya memakai garis tipis selebar
                        kolom di bawah nama, dan hasilnya terbaca sebagai garis
                        bawah baris, bukan sebagai batang data. Pendek dan
                        rata kanan membuatnya jelas sebuah penanda. */}
                    <span
                      aria-hidden
                      className="h-0.5 w-14 shrink-0 overflow-hidden rounded-full"
                    >
                      <span
                        className="block h-full rounded-full bg-[var(--accent)]"
                        style={{
                          width: `${Math.max(10, (a.jumlah / maksAlutsista) * 100)}%`,
                        }}
                      />
                    </span>
                    <span className="w-4 shrink-0 text-right text-[15px] font-semibold tabular-nums text-[var(--ink-soft)]">
                      {a.jumlah}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </Card>

      {/* Kartu terpisah, bukan bagian di dalam Kartu A: kartu gabungan di
          atas adalah satu ANALISIS pekan ini, sementara ini DAFTAR SUMBER
          PRIMER. Dua saudara di dalam pembungkus gap-3 sm:gap-4 tetap
          terbaca satu kelompok tanpa perlu bersarang. */}
      <Card>
        <SectionTitle
          title={periodeDipilih ? "Berita periode terpilih" : "Berita minggu ini"}
          hint={
            // Daftar ini mengikuti periode yang dipilih di pemilih atas:
            // minggu terbaru dari server, periode arsip dimuat dari backend
            // per rentang tanggalnya.
            `Artikel terbit ${formatPeriode(periodeMulaiBerita, periodeSelesaiBerita)}` +
            (cakupanDipilih ? ` · ${LABEL_CAKUPAN[cakupanDipilih]}` : " · semua kategori") +
            ", mengikuti pilihan di atas"
          }
          right={
            <span className="neu-in rounded-full px-3 py-1 text-[15px] font-semibold tabular-nums">
              {beritaMatra.length}
            </span>
          }
        />
        {galatBeritaArsip ? (
          <div className="neu-in flex h-40 items-center justify-center px-6 text-center text-[16px] text-[var(--ink-soft)]">
            Berita periode ini gagal dimuat ({galatBeritaArsip}). Pilih ulang
            periode untuk mencoba lagi.
          </div>
        ) : (
          <DaftarBeritaMingguan data={beritaMatra} memuat={memuatBerita} />
        )}
        {jumlahTersimpan !== null && !galatBeritaArsip && (
          // Kejujuran angka di atas kesan lengkap, sesuai prinsip halaman
          // Tentang Data: selalu sebut berapa yang TERSIMPAN untuk periode
          // ini, supaya batas muat per permintaan tidak terbaca sebagai
          // batas data.
          <p className="mt-3 text-[15px] leading-relaxed text-[var(--ink-faint)]">
            {jumlahTersimpan > beritaPeriode.length
              ? `Menampilkan ${beritaPeriode.length} dari ${jumlahTersimpan} berita relevan tersimpan pada periode ini (batas muat ${BATAS_BERITA_PERIODE} berita per permintaan).`
              : `Seluruh ${jumlahTersimpan} berita relevan yang tersimpan pada periode ini ditampilkan.`}
            {!cakupanDipilih &&
              !memuat &&
              jumlahTersimpan !== laporan.jumlah_berita &&
              // Laporan mingguan dihitung job Senin pagi
              // (crawler/laporan_mingguan.py), daftar ini dibaca dari
              // /api/berita SEKARANG, kriteria penyaringnya SAMA (relevan +
              // status_ai selesai), jadi selisihnya murni soal WAKTU: berita
              // yang baru selesai diproses AI atau dikoreksi admin sesudah
              // laporan dibuat akan terlihat di daftar ini lebih dulu.
              ` Laporan mingguan mencatat ${laporan.jumlah_berita} berita untuk periode ini; selisihnya berasal dari berita yang diproses atau dikoreksi sesudah laporan disusun.`}
          </p>
        )}
      </Card>
    </div>
  );
}
