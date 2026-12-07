import type { ReactNode } from "react";
import BanerGalat from "@/components/BanerGalat";
import { BadgeAsal } from "@/components/ui";
import {
  ambilAman,
  ambilJumlahBerita,
  ambilMeta,
  ambilSumber,
  type SumberApi,
} from "@/lib/api";
import { META_DATA, NEGARA } from "@/lib/mock-data";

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

/**
 * Pengelompokan bagian halaman, TANPA kartu. Kedalaman (.neu) dipakai hanya
 * untuk hero, satu-satunya elemen yang berhak menandakan "mulai di sini".
 * Sisanya dipisahkan spasi dan garis rambut, sesuai aturan satu-lapis di
 * globals.css: kartu di dalam kartu dihapus, bukan dirapikan.
 */
function Bagian({
  judul,
  hint,
  children,
}: {
  judul: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <section className="border-t border-[var(--shadow-dark)]/40 pt-8">
      <h2 className="text-[19px] font-semibold tracking-tight">{judul}</h2>
      {hint && (
        <p className="mt-2 max-w-2xl text-[17px] leading-relaxed text-[var(--ink-soft)]">
          {hint}
        </p>
      )}
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Blok({ judul, children }: { judul: string; children: ReactNode }) {
  return (
    <div>
      <h3 className="text-sm font-semibold tracking-tight">{judul}</h3>
      <div className="mt-2 space-y-2 text-[17px] leading-relaxed text-[var(--ink-soft)]">
        {children}
      </div>
    </div>
  );
}

const tgl = (iso: string) =>
  new Date(iso).toLocaleDateString("id-ID", { dateStyle: "long" });

export default async function TentangDataPage() {
  // Server Component (langkah 4g, perombakan rute 1 September 2026), dulu
  // membaca berita/meta/sumber lewat useToko(), sekarang mengambil sendiri.
  // Halaman ini murni baca (tanpa useState/handler apa pun), jadi tidak ada
  // alasan menariknya ke client bundle.
  // Jumlah berita dihitung backend atas SELURUH berita layak tampil (bukan
  // dari daftar yang dimuat dan dipotong batas), supaya angka di halaman
  // transparansi ini tidak ikut terpotong.
  const [{ data: jumlah, galat }, { data: meta }, { data: sumber }] =
    await Promise.all([
      ambilAman(ambilJumlahBerita(), { jumlah: 0, per_asal: {} }),
      ambilAman(ambilMeta(), null),
      ambilAman(ambilSumber(), []),
    ]);

  const dariCrawler = jumlah.per_asal.crawler ?? 0;
  const dariAdmin = jumlah.per_asal.admin_input ?? 0;

  const sumberDikecualikan = sumber.filter((s) => s.jumlah_berita === 0).length;

  return (
    <main className="flex flex-col gap-8 sm:gap-10">
      <BanerGalat pesan={galat} />
      <div className="neu p-5 sm:p-8">
        <p className="label-xs">Transparansi</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">
          Tentang Data
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--ink-soft)]">
          Dashboard ini beroperasi murni berbasis OSINT: hanya mengagregasi
          informasi yang telah dipublikasikan secara terbuka oleh media massa
          dan kanal resmi. Tidak ada akses ke data tertutup atau rahasia.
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
              {tgl(META_DATA.rentang_data.dari)} s.d.{" "}
              {tgl(META_DATA.rentang_data.sampai)}
            </p>
          </div>
          <div className="neu-in p-4">
            <p className="label-xs">Filter default</p>
            <p className="mt-1 text-sm font-semibold">
              {tgl(META_DATA.rentang_default.dari)} s.d.{" "}
              {tgl(META_DATA.rentang_default.sampai)}
            </p>
          </div>
          <div className="neu-in p-4">
            <p className="label-xs">Cakupan</p>
            <p className="mt-1 text-sm font-semibold">
              {NEGARA.length} negara, {jumlah.jumlah} berita
            </p>
          </div>
        </div>
      </div>

      {/*
        RINGKASAN, ditambahkan setelah kritik desain 20 Agustus 2026.
        Temuan paling meyakinkan di halaman ini (media Indonesia memblokir
        crawler AI) sebelumnya jadi paragraf terakhir, terkecil, dan paling
        pudar. Untuk pembaca yang melihat halaman ini sekali dan singkat
        tanpa penjelasan (lihat PRODUCT.md), itu berarti bukti terkuatnya
        nyaris tidak pernah terbaca. Strip ini membawanya ke depan, dengan
        kontras penuh, sebelum bagian rinci di bawah.
      */}
      <section aria-label="Ringkasan kejujuran data">
        <p className="label-xs">Yang perlu diketahui dalam 10 detik</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <div className="neu-in p-4">
            <p className="text-sm font-semibold text-[var(--ink)]">
              Media Indonesia sebagian besar tertutup bagi crawler ini
            </p>
            <p className="mt-1.5 text-[17px] leading-relaxed text-[var(--ink-soft)]">
              Dari empat media Indonesia yang diperiksa, tiga (Antara, Tempo,
              Republika) memblokir perayap AI secara khusus di{" "}
              <code>robots.txt</code>-nya. CNN Indonesia satu-satunya yang
              tersisa untuk pengambilan otomatis; sisanya hanya bisa masuk
              lewat input manual admin.
            </p>
          </div>
          <div className="neu-in p-4">
            <p className="text-sm font-semibold text-[var(--ink)]">
              Angka yang kurang lengkap tetap ditampilkan apa adanya
            </p>
            <p className="mt-1.5 text-[17px] leading-relaxed text-[var(--ink-soft)]">
              {sumberDikecualikan > 0
                ? `${sumberDikecualikan} dari ${sumber.length} sumber terdaftar belum menghasilkan satu berita pun, dan tetap tercantum di tabel di bawah.`
                : "Setiap sumber terdaftar tercantum di tabel di bawah, termasuk yang belum menghasilkan berita."}{" "}
              Sumber yang dikecualikan atas dasar etika juga dicatat beserta
              alasannya, bukan disembunyikan.
            </p>
          </div>
        </div>
      </section>

      <Bagian judul="Asal input berita">
        <p className="max-w-2xl text-[17px] leading-relaxed text-[var(--ink-soft)]">
          Setiap berita diberi penanda asal agar pembaca dapat membedakan
          hasil pengumpulan otomatis dari entri yang dimasukkan admin.
          Keduanya diproses oleh pipeline AI yang sama.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <div className="neu-in flex items-center gap-4 p-4">
            <BadgeAsal asal="crawler" />
            <div>
              <p className="text-lg font-semibold tabular-nums">
                {dariCrawler}
              </p>
              <p className="text-[15px] text-[var(--ink-soft)]">
                Dikumpulkan otomatis dari RSS resmi dan GDELT
              </p>
            </div>
          </div>
          <div className="neu-in flex items-center gap-4 p-4">
            <BadgeAsal asal="admin_input" />
            <div>
              <p className="text-lg font-semibold tabular-nums">
                {dariAdmin}
              </p>
              <p className="text-[15px] text-[var(--ink-soft)]">
                Dimasukkan manual lewat panel admin
              </p>
            </div>
          </div>
        </div>
      </Bagian>

      <Bagian
        judul="Cakupan negara prototipe"
        hint="Indonesia sebagai poros analisis, ditambah 10 negara dengan kerja sama militer aktif. Seluruhnya kini punya kata kunci penyaring di crawler. Daftar ini masih perlu divalidasi ulang seiring crawler berjalan; negara dengan volume berita terlalu rendah dapat diganti."
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {NEGARA.map((n) => (
            <div key={n.kode} className="neu-in p-4">
              <p className="text-sm font-semibold">
                {n.nama}{" "}
                <span className="text-[15px] font-medium text-[var(--ink-faint)]">
                  {n.kode}
                </span>
              </p>
              <p className="mt-1 text-[15px] leading-relaxed text-[var(--ink-soft)]">
                {n.konteks}
              </p>
            </div>
          ))}
        </div>
      </Bagian>

      <Bagian judul="Kriteria & kepatuhan">
        <div className="grid gap-8 lg:grid-cols-2">
          <Blok judul="Kriteria inklusi berita">
            <p>
              Berita dimasukkan hanya jika menyebut entitas konkret: nama
              sistem senjata/platform, spesifikasi teknis, atau nilai/isi
              kontrak pengadaan. Isu diplomatik semata tidak dimasukkan.
            </p>
            <p>
              Kerja sama militer dibatasi pada tiga bentuk berikut. Pendidikan
              militer dan pertukaran taruna dikecualikan karena minim konten
              teknologi.
            </p>
            <ul className="mt-2 space-y-2">
              {KRITERIA.map((k) => (
                <li key={k.judul} className="neu-in p-3">
                  <p className="text-[16px] font-semibold text-[var(--ink)]">
                    {k.judul}
                  </p>
                  <p className="mt-0.5 text-[16px]">{k.isi}</p>
                </li>
              ))}
            </ul>
          </Blok>

          <Blok judul="Disclaimer konten AI">
            <p>
              Ringkasan inti, unsur 5W1H, dan klasifikasi matra pada dashboard
              ini dihasilkan otomatis oleh model bahasa. Hasilnya dapat
              mengandung kesalahan interpretasi.
            </p>
            <p>
              Model yang dipakai:{" "}
              {meta?.model_versi_terpakai?.length ? (
                <strong className="text-[var(--ink)]">
                  {meta.model_versi_terpakai.join(", ")}
                </strong>
              ) : (
                "belum tercatat, karena belum ada ringkasan tersimpan"
              )}
              . Pemrosesan berjalan di server lokal, bukan lewat API berbayar
              pihak ketiga; teks berita tidak dikirim keluar mesin.
            </p>
            <p>
              Unsur 5W1H disimpan sebagai field individual untuk keperluan
              evaluasi rubrik, sementara yang ditampilkan ke pembaca adalah
              ringkasan paragraf padu.
            </p>
            <p className="font-medium text-[var(--ink)]">
              Ringkasan bukan laporan resmi maupun produk intelijen. Selalu
              rujuk tautan sumber asli untuk verifikasi.
            </p>
          </Blok>
        </div>

        <div className="mt-8 grid gap-8 lg:grid-cols-2">
          <Blok judul="Etika pengumpulan data">
            <p>
              <code>robots.txt</code> dan <code>ToS</code> setiap sumber
              diperiksa sebelum pengambilan otomatis. RSS resmi dan API
              (GDELT) diprioritaskan di atas scraping langsung.
            </p>
            <p>
              Rate limiting crawler: jeda 3 detik antar-request RSS dan 6
              detik antar-permintaan GDELT, dengan batas 1x crawl per hari per
              sumber. Batas harian ditegakkan lewat catatan eksekusi di basis
              data, bukan oleh jadwalnya; penjadwal yang dijalankan ulang
              manual tetap ditolak selama belum 20 jam sejak eksekusi
              terakhir.
            </p>
            <p>
              Halaman artikel hanya diambil dari domain yang{" "}
              <code>robots.txt</code>-nya sudah diperiksa manual dan tidak
              berkeberatan. Situs yang memblokir perayap AI secara khusus
              dikecualikan walaupun aturannya mengizinkan agen umum.
            </p>
            <p>
              <code>Crawl-delay</code> yang diminta situs dipatuhi apa
              adanya, bahkan ketika jauh lebih lambat dari jeda kami sendiri.
              Bila jeda yang diminta membuat satu sumber menahan antrean,
              yang dikurangi adalah jumlah halaman per hari, bukan jedanya.
            </p>
            <p>
              Setiap berita menyimpan <code>url_asli</code>,{" "}
              <code>nama_media</code>, dan <code>tanggal_akses</code>, lalu
              ditampilkan sebagai tautan ke sumber asli, bukan reproduksi
              teks penuh.
            </p>
          </Blok>

          <Blok judul="Akses & batasan prototipe">
            <p>
              Seluruh dashboard memerlukan akun sejak 9 September 2026 (tiga
              peran: Pengguna, Pengelola, Admin). Akun dibuat oleh Admin,
              tanpa flow registrasi mandiri; masa berlaku sesi berbeda per
              peran (Admin paling ketat) dan token dicabut di server saat
              logout, ganti password, atau akun dinonaktifkan.
            </p>
            <p>
              Deduplikasi masih memakai hash judul dan tanggal; kemiripan
              semantik berbasis embedding direncanakan pada fase lanjut.
            </p>
            <p className="font-medium text-[var(--ink)]">
              Seluruh angka pada halaman ini dibaca langsung dari basis data,
              termasuk berita yang belum atau gagal diproses AI. Berita hasil
              input admin tersimpan di basis data yang sama dengan hasil
              crawler, dan hanya dibedakan oleh penanda asal input.
            </p>
          </Blok>
        </div>

        <div className="mt-8">
          <Blok judul="Retensi data (teks artikel)">
            <p>
              Judul, tanggal, ringkasan AI, klasifikasi, negara, dan entitas
              alutsista disimpan permanen, angka dan tren di dashboard ini
              tidak pernah berkurang seiring waktu. Yang dibatasi hanya teks
              PENUH artikel: setelah 12 bulan (berita relevan) atau 90 hari
              (berita yang dinilai tidak relevan/gagal diproses), teksnya
              dikosongkan dari server dan hanya bisa dibaca lagi lewat tautan
              sumber aslinya. Berita yang labelnya pernah dikoreksi manusia
              tidak pernah diarsipkan teksnya, itu data evaluasi.
            </p>
            <p>
              {meta && meta.total_teks_diarsipkan > 0
                ? `${meta.total_teks_diarsipkan} dari ${meta.total_berita} berita di basis data saat ini sudah masuk kategori ini.`
                : "Belum ada berita yang masuk kategori ini, wajar untuk dataset yang masih baru berjalan beberapa bulan."}
            </p>
          </Blok>
        </div>
      </Bagian>

      <Bagian
        judul="Daftar sumber & tier kredibilitas"
        hint="Dibaca langsung dari basis data, termasuk sumber yang belum menghasilkan berita. Kolom robots.txt memuat tanggal pemeriksaan manual sebelum sumber dipakai."
      >
        {sumber.length === 0 ? (
          <div className="neu-in flex h-24 items-center justify-center px-6 text-center text-xs text-[var(--ink-soft)]">
            Daftar sumber belum dapat dimuat dari backend.
          </div>
        ) : (
          <div className="scroll-edge-r">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-[17px]">
                <TabelSumberIsi sumber={sumber} tgl={tgl} />
              </table>
            </div>
          </div>
        )}
        <p className="mt-4 text-[17px] leading-relaxed text-[var(--ink-soft)]">
          Janes tercantum di brief sebagai kandidat sumber, tetapi{" "}
          <code>robots.txt</code>-nya melarang seluruh perayap, sehingga
          dikeluarkan. The Diplomat dan IDRW dikecualikan atas dasar etika:
          keduanya mengizinkan agen umum tetapi memblokir perayap AI secara
          khusus, sedangkan sistem ini memang memberikan teks artikel ke
          model bahasa. Isi dari ketiganya hanya dapat masuk lewat input
          manual admin.
        </p>
        <p className="mt-2 text-[17px] leading-relaxed text-[var(--ink-soft)]">
          Pemeriksaan lanjutan pada 20 Agustus 2026 menambah dua belas media
          ke daftar yang dikecualikan atas dasar yang sama, di antaranya USNI
          News, The Defense Post, Yonhap, dan Defense One. Rincian temuan
          soal media Indonesia ada di ringkasan bagian atas halaman ini.
        </p>
      </Bagian>
    </main>
  );
}

function TabelSumberIsi({
  sumber,
  tgl,
}: {
  sumber: SumberApi[];
  tgl: (iso: string) => string;
}) {
  return (
    <>
      <thead>
        <tr className="label-xs">
          <th className="pb-3 pr-4 font-semibold">Sumber</th>
          <th className="pb-3 pr-4 font-semibold">Tier</th>
          <th className="pb-3 pr-4 font-semibold">Negara asal</th>
          <th className="pb-3 pr-4 text-right font-semibold">Berita</th>
          <th className="pb-3 font-semibold">robots.txt</th>
        </tr>
      </thead>
      <tbody>
        {sumber.map((s) => (
          <tr key={s.nama_media} className="align-top">
            <td className="py-2 pr-4 font-medium">
              {s.nama_media}
              {s.catatan_kepatuhan && (
                <span className="mt-0.5 block text-[15px] leading-relaxed font-normal text-[var(--ink-faint)]">
                  {s.catatan_kepatuhan}
                </span>
              )}
            </td>
            <td className="py-2 pr-4 text-[var(--ink-soft)]">
              {s.tier_kredibilitas}
            </td>
            <td className="py-2 pr-4 text-[var(--ink-soft)]">
              {s.negara_asal ?? "belum tercatat"}
            </td>
            <td className="py-2 pr-4 text-right tabular-nums text-[var(--ink-soft)]">
              {s.jumlah_berita}
            </td>
            <td className="py-2 text-[var(--ink-soft)]">
              {s.robots_dicek_pada ? tgl(s.robots_dicek_pada) : "belum diperiksa"}
            </td>
          </tr>
        ))}
      </tbody>
    </>
  );
}
