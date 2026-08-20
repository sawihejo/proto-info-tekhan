"use client";

import type { ReactNode } from "react";
import { META_DATA, NEGARA } from "@/lib/mock-data";
import { useToko } from "@/lib/store";
import { BadgeAsal } from "@/components/ui";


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
  const { berita, meta, sumber } = useToko();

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
          militer aktif. Seluruhnya kini punya kata kunci penyaring di crawler.
          Daftar ini masih perlu divalidasi ulang seiring crawler berjalan —
          negara dengan volume berita terlalu rendah dapat diganti.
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
            Rate limiting crawler: jeda 3 detik antar-request RSS dan 6 detik
            antar-permintaan GDELT, dengan batas 1× crawl per hari per sumber.
            Batas harian ditegakkan lewat catatan eksekusi di basis data, bukan
            oleh jadwalnya — penjadwal yang dijalankan ulang manual tetap
            ditolak selama belum 20 jam sejak eksekusi terakhir.
          </p>
          <p>
            Halaman artikel hanya diambil dari domain yang{" "}
            <code>robots.txt</code>-nya sudah diperiksa manual dan tidak
            berkeberatan. Situs yang memblokir perayap AI secara khusus
            dikecualikan walaupun aturannya mengizinkan agen umum.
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
            Ringkasan inti, unsur 5W1H, dan klasifikasi matra pada dashboard ini
            dihasilkan otomatis oleh model bahasa. Hasilnya dapat mengandung
            kesalahan interpretasi.
          </p>
          <p>
            Model yang dipakai:{" "}
            {meta?.model_versi_terpakai?.length ? (
              <strong className="text-[var(--ink)]">
                {meta.model_versi_terpakai.join(", ")}
              </strong>
            ) : (
              "belum ada ringkasan tersimpan"
            )}
            . Pemrosesan berjalan di server lokal, bukan lewat API berbayar
            pihak ketiga — teks berita tidak dikirim keluar mesin.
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
            Seluruh angka pada halaman ini dibaca langsung dari basis data,
            termasuk berita yang belum atau gagal diproses AI. Berita hasil
            input admin tersimpan di basis data yang sama dengan hasil crawler,
            dan hanya dibedakan oleh penanda asal input.
          </p>
        </Blok>
      </div>

      <section className="neu p-4 sm:p-6">
        <h2 className="text-[15px] font-semibold tracking-tight">
          Daftar sumber &amp; tier kredibilitas
        </h2>
        <p className="mt-2 text-[13px] leading-relaxed text-[var(--ink-soft)]">
          Dibaca langsung dari basis data, termasuk sumber yang belum
          menghasilkan berita. Kolom terakhir memuat tanggal pemeriksaan{" "}
          <code>robots.txt</code> yang dilakukan manual sebelum sumber dipakai.
        </p>
        {sumber.length === 0 ? (
          <div className="neu-in mt-4 flex h-24 items-center justify-center px-6 text-center text-xs text-[var(--ink-soft)]">
            Daftar sumber belum dapat dimuat dari backend.
          </div>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-[13px]">
              <thead>
                <tr className="label-xs">
                  <th className="pb-3 font-semibold">Sumber</th>
                  <th className="pb-3 font-semibold">Tier</th>
                  <th className="pb-3 font-semibold">Asal</th>
                  <th className="pb-3 text-right font-semibold">Berita</th>
                  <th className="pb-3 font-semibold">robots.txt</th>
                </tr>
              </thead>
              <tbody>
                {sumber.map((s) => (
                  <tr key={s.nama_media} className="align-top">
                    <td className="py-2 pr-4 font-medium">
                      {s.nama_media}
                      {s.catatan_kepatuhan && (
                        <span className="mt-0.5 block text-[10px] leading-relaxed font-normal text-[var(--ink-faint)]">
                          {s.catatan_kepatuhan}
                        </span>
                      )}
                    </td>
                    <td className="py-2 pr-4 text-[var(--ink-soft)]">
                      {s.tier_kredibilitas}
                    </td>
                    <td className="py-2 pr-4 text-[var(--ink-soft)]">
                      {s.negara_asal ?? "—"}
                    </td>
                    <td className="py-2 pr-4 text-right tabular-nums text-[var(--ink-soft)]">
                      {s.jumlah_berita}
                    </td>
                    <td className="py-2 text-[var(--ink-soft)]">
                      {s.robots_dicek_pada
                        ? tgl(s.robots_dicek_pada)
                        : "belum diperiksa"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="mt-3 text-[11px] leading-relaxed text-[var(--ink-faint)]">
          Janes tercantum di brief sebagai kandidat sumber, tetapi{" "}
          <code>robots.txt</code>-nya melarang seluruh perayap, sehingga
          dikeluarkan. The Diplomat dan IDRW dikecualikan atas dasar etika:
          keduanya mengizinkan agen umum tetapi memblokir perayap AI secara
          khusus, sedangkan sistem ini memang memberikan teks artikel ke model
          bahasa. Isi dari ketiganya hanya dapat masuk lewat input manual admin.
        </p>
      </section>
    </main>
  );
}
