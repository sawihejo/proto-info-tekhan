"use client";

import type { ReactNode } from "react";
import { META_DATA, NEGARA } from "@/lib/mock-data";
import { useToko } from "@/lib/store";
import { BadgeAsal } from "@/components/ui";

const SUMBER = [
  { nama: "Kemhan RI & kanal resmi TNI", tier: "Resmi", metode: "RSS resmi" },
  { nama: "US Department of Defense / Space Force / Cyber Command", tier: "Resmi", metode: "RSS resmi" },
  { nama: "Australian Department of Defence", tier: "Resmi", metode: "RSS resmi" },
  { nama: "BSSN & BRIN", tier: "Resmi", metode: "RSS resmi" },
  { nama: "Janes", tier: "Spesialis Pertahanan", metode: "RSS / GDELT" },
  { nama: "Defense News", tier: "Spesialis Pertahanan", metode: "RSS" },
  { nama: "Naval News", tier: "Spesialis Pertahanan", metode: "RSS" },
  { nama: "The Diplomat", tier: "Media Umum", metode: "RSS" },
  { nama: "GDELT Project API", tier: "Media Umum", metode: "API agregator" },
  { nama: "Input manual admin", tier: "—", metode: "Form panel admin" },
];

const KRITERIA = [
  {
    judul: "Latihan militer bersama",
    isi: "Latihan bilateral atau multilateral yang melibatkan satuan Indonesia dan negara mitra.",
  },
  {
    judul: "Pengadaan/transfer alutsista",
    isi: "Kontrak, serah terima, produksi bersama, atau alih teknologi sistem senjata.",
  },
  {
    judul: "Perjanjian pertahanan resmi",
    isi: "MoU atau kesepakatan bilateral yang memuat dimensi teknis, bukan pernyataan politik semata.",
  },
];

function Blok({ judul, children }: { judul: string; children: ReactNode }) {
  return (
    <section className="neu p-4 sm:p-6">
      <h2 className="text-[15px] font-semibold tracking-tight">{judul}</h2>
      <div className="mt-3 space-y-2 text-[13px] leading-relaxed text-[var(--ink-soft)]">
        {children}
      </div>
    </section>
  );
}

const tgl = (iso: string) =>
  new Date(iso).toLocaleDateString("id-ID", { dateStyle: "long" });

export default function TentangDataPage() {
  const { berita, meta } = useToko();

  const dariCrawler = berita.filter((b) => b.asal_input === "crawler").length;
  const dariAdmin = berita.filter((b) => b.asal_input === "admin_input").length;

  return (
    <main className="flex flex-col gap-4 sm:gap-6">
      <div className="neu p-5 sm:p-8">
        <p className="label-xs">Transparansi</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">
          Tentang Data
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--ink-soft)]">
          Dashboard ini beroperasi murni berbasis OSINT — hanya mengagregasi
          informasi yang telah dipublikasikan secara terbuka oleh media massa dan
          kanal resmi. Tidak ada akses ke data tertutup atau rahasia.
        </p>

        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="neu-in p-4">
            <p className="label-xs">Crawl terakhir</p>
            <p className="mt-1 text-sm font-semibold">
              {meta?.crawl_terakhir
                ? new Date(meta.crawl_terakhir).toLocaleString("id-ID")
                : "belum ada"}
            </p>
          </div>
          <div className="neu-in p-4">
            <p className="label-xs">Rentang pengumpulan</p>
            <p className="mt-1 text-sm font-semibold">
              {tgl(META_DATA.rentang_data.dari)} –{" "}
              {tgl(META_DATA.rentang_data.sampai)}
            </p>
          </div>
          <div className="neu-in p-4">
            <p className="label-xs">Filter default</p>
            <p className="mt-1 text-sm font-semibold">
              {tgl(META_DATA.rentang_default.dari)} –{" "}
              {tgl(META_DATA.rentang_default.sampai)}
            </p>
          </div>
          <div className="neu-in p-4">
            <p className="label-xs">Cakupan</p>
            <p className="mt-1 text-sm font-semibold">
              {NEGARA.length} negara · {berita.length} berita
            </p>
          </div>
        </div>
      </div>

      {/* Asal input */}
      <section className="neu p-4 sm:p-6">
        <h2 className="text-[15px] font-semibold tracking-tight">
          Asal input berita
        </h2>
        <p className="mt-2 text-[13px] leading-relaxed text-[var(--ink-soft)]">
          Setiap berita diberi penanda asal agar pembaca dapat membedakan hasil
          pengumpulan otomatis dari entri yang dimasukkan admin. Keduanya
          diproses oleh pipeline AI yang sama.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <div className="neu-in flex items-center gap-4 p-4">
            <BadgeAsal asal="crawler" />
            <div>
              <p className="text-lg font-semibold tabular-nums">{dariCrawler}</p>
              <p className="text-[11px] text-[var(--ink-soft)]">
                Dikumpulkan otomatis dari RSS resmi dan GDELT
              </p>
            </div>
          </div>
          <div className="neu-in flex items-center gap-4 p-4">
            <BadgeAsal asal="admin_input" />
            <div>
              <p className="text-lg font-semibold tabular-nums">{dariAdmin}</p>
              <p className="text-[11px] text-[var(--ink-soft)]">
                Dimasukkan manual lewat panel admin
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Negara */}
      <section className="neu p-4 sm:p-6">
        <h2 className="text-[15px] font-semibold tracking-tight">
          Cakupan negara prototipe
        </h2>
        <p className="mt-2 text-[13px] leading-relaxed text-[var(--ink-soft)]">
          Indonesia sebagai poros analisis, ditambah 10 negara dengan kerja sama
          militer aktif. Daftar ini masih perlu divalidasi ulang saat crawler
          berjalan — negara dengan volume berita terlalu rendah dapat diganti.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {NEGARA.map((n) => (
            <div key={n.kode} className="neu-in p-4">
              <p className="text-sm font-semibold">
                {n.nama}{" "}
                <span className="text-[10px] font-medium text-[var(--ink-faint)]">
                  {n.kode}
                </span>
              </p>
              <p className="mt-1 text-[11px] leading-relaxed text-[var(--ink-soft)]">
                {n.konteks}
              </p>
            </div>
          ))}
        </div>
      </section>

      <div className="grid gap-4 sm:gap-6 lg:grid-cols-2">
        <Blok judul="Kriteria inklusi berita">
          <p>
            Berita dimasukkan hanya jika menyebut entitas konkret: nama sistem
            senjata/platform, spesifikasi teknis, atau nilai/isi kontrak
            pengadaan. Isu diplomatik semata tidak dimasukkan.
          </p>
          <p>
            Kerja sama militer dibatasi pada tiga bentuk berikut. Pendidikan
            militer dan pertukaran taruna dikecualikan karena minim konten
            teknologi.
          </p>
          <ul className="mt-2 space-y-2">
            {KRITERIA.map((k) => (
              <li key={k.judul} className="neu-in p-3">
                <p className="text-[12px] font-semibold text-[var(--ink)]">
                  {k.judul}
                </p>
                <p className="mt-0.5 text-[12px]">{k.isi}</p>
              </li>
            ))}
          </ul>
        </Blok>

        <Blok judul="Etika pengumpulan data">
          <p>
            <code>robots.txt</code> dan ToS setiap sumber diperiksa sebelum
            pengambilan otomatis. RSS resmi dan API (GDELT) diprioritaskan di
            atas scraping langsung.
          </p>
          <p>
            Rate limiting crawler: 1× crawl per hari per sumber, dengan jeda 2–3
            detik antar-request.
          </p>
          <p>
            Setiap berita menyimpan <code>url_asli</code>,{" "}
            <code>nama_media</code>, dan <code>tanggal_akses</code>, lalu
            ditampilkan sebagai tautan ke sumber asli — bukan reproduksi teks
            penuh.
          </p>
        </Blok>

        <Blok judul="Disclaimer konten AI">
          <p>
            Ringkasan paragraf, unsur 5W1H, dan klasifikasi matra pada dashboard
            ini dihasilkan otomatis oleh model bahasa (Claude API). Hasilnya
            dapat mengandung kesalahan interpretasi.
          </p>
          <p>
            Unsur 5W1H disimpan sebagai field individual untuk keperluan evaluasi
            rubrik, sementara yang ditampilkan ke pembaca adalah ringkasan
            paragraf padu.
          </p>
          <p className="font-medium text-[var(--ink)]">
            Ringkasan bukan laporan resmi maupun produk intelijen. Selalu rujuk
            tautan sumber asli untuk verifikasi.
          </p>
        </Blok>

        <Blok judul="Akses & batasan prototipe">
          <p>
            Dashboard bersifat publik dan dapat dibaca tanpa akun. Login hanya
            diperlukan untuk panel admin (satu akun, tanpa flow registrasi atau
            reset password).
          </p>
          <p>
            Deduplikasi masih memakai hash judul + tanggal; kemiripan semantik
            berbasis embedding direncanakan pada fase lanjut.
          </p>
          <p className="font-medium text-[var(--ink)]">
            Seluruh angka pada tampilan ini masih data contoh untuk kebutuhan uji
            antarmuka. Berita hasil input admin tersimpan di peramban ini saja
            dan belum dikirim ke basis data.
          </p>
        </Blok>
      </div>

      <section className="neu p-4 sm:p-6">
        <h2 className="text-[15px] font-semibold tracking-tight">
          Daftar sumber &amp; tier kredibilitas
        </h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[520px] text-left text-[13px]">
            <thead>
              <tr className="label-xs">
                <th className="pb-3 font-semibold">Sumber</th>
                <th className="pb-3 font-semibold">Tier</th>
                <th className="pb-3 font-semibold">Metode</th>
              </tr>
            </thead>
            <tbody>
              {SUMBER.map((s) => (
                <tr key={s.nama} className="align-middle">
                  <td className="py-2 pr-4 font-medium">{s.nama}</td>
                  <td className="py-2 pr-4 text-[var(--ink-soft)]">{s.tier}</td>
                  <td className="py-2 text-[var(--ink-soft)]">{s.metode}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
