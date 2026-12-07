/**
 * Pemetaan bentuk mentah API -> tipe domain Berita frontend.
 *
 * Dipisah dari lib/api.ts (bukan sekadar diekspor dari sana) supaya modul
 * ini TIDAK PERNAH mengimpor next/headers (lib/sesi-server.ts, dipakai
 * lib/api.ts untuk memasang token di Server Component). lib/api-admin.ts
 * (dipakai Client Component app/admin/page.tsx) butuh fungsi pemetaan yang
 * sama persis dengan lib/api.ts supaya dua sumber data (cache Server
 * Component vs fetch langsung panel admin) tidak diam-diam berbeda bentuk
 * tapi kalau fungsi ini tinggal di lib/api.ts, mengimpornya (bahkan lewat
 * dynamic import()) tetap menarik next/headers ke bundle klien dan
 * menggagalkan build (Turbopack menolak modul yang bergantung next/headers
 * ter-bundle ke Client Component, terlepas dari simbol mana yang benar-benar
 * dipakai).
 */

import type { AsalInput, Berita, KategoriTambahan, Matra, TierSumber } from "./types";

/** Bentuk mentah dari backend, dipisah dari tipe domain frontend supaya
 * perubahan di API terlihat sebagai error tipe di satu tempat, bukan menyebar. */
export interface BeritaApi {
  id: number;
  judul: string;
  url: string;
  tanggal_terbit: string | null;
  tanggal_crawl: string;
  bahasa: string | null;
  nama_media: string | null;
  tier: string | null;
  negara_kode: string | null;
  negara_terlibat: string[];
  matra: string | null;
  bentuk: string | null;
  confidence: number | null;
  relevan: boolean | null;
  matra_ai: string | null;
  kategori_tambahan: string | null;
  kategori_tambahan_ai: string | null;
  asal_input: string;
  ditambahkan_oleh: string | null;
  entitas: string[];
  catatan_filter?: string | null;
  teks_diarsipkan_pada?: string | null;
  ringkasan?: {
    what: string | null;
    who: string | null;
    when: string | null;
    where: string | null;
    why: string | null;
    how: string | null;
    ringkasan_inti: string;
    model_versi: string;
    dihasilkan_pada: string;
  } | null;
}

/** Ubah bentuk API menjadi tipe domain frontend.
 *
 * Diekspor (dengan nama lebih panjang) karena lib/api-admin.ts memanggil
 * endpoint yang sama tanpa cache dan harus menghasilkan bentuk yang persis
 * sama, dua pemeta terpisah akan berbeda diam-diam begitu API berubah.
 */
export function keBeritaDariApi(b: unknown): Berita {
  return keBerita(b as BeritaApi);
}

export function keBerita(b: BeritaApi): Berita {
  return {
    id: String(b.id),
    judul: b.judul,
    url: b.url,
    nama_media: b.nama_media ?? "Tidak diketahui",
    tier: (b.tier as TierSumber) ?? "Media Umum",
    catatan_filter: b.catatan_filter ?? null,
    // Berita tanpa tanggal terbit tetap ditampilkan, memakai tanggal crawl
    // sebagai pengganti, membuangnya berarti kehilangan berita hanya karena
    // feed sumbernya tidak menyertakan tanggal.
    tanggal_terbit: (b.tanggal_terbit ?? b.tanggal_crawl).slice(0, 10),
    tanggal_crawl: b.tanggal_crawl.slice(0, 10),
    bahasa: b.bahasa ?? "en",
    negara_kode: b.negara_kode ?? "IDN",
    negara_terlibat: b.negara_terlibat,
    role: "pelaku",
    // TIDAK ada fallback default (mis. "lintas-matra") lagi: berita tanpa
    // matra/kategori_tambahan tetap ditampilkan sebagai null apa adanya,
    // memaksakan default itu persis kelemahan konseptual yang diperbaiki
    // saat taksonomi matra/kategori tambahan dipisah.
    matra: (b.matra as Matra | null) ?? null,
    matra_ai: (b.matra_ai as Matra) ?? undefined,
    kategori_tambahan: (b.kategori_tambahan as KategoriTambahan | null) ?? null,
    kategori_tambahan_ai: (b.kategori_tambahan_ai as KategoriTambahan) ?? undefined,
    bentuk: (b.bentuk as Berita["bentuk"]) ?? "lainnya",
    confidence: b.confidence ?? 0,
    entitas: b.entitas,
    asal_input: b.asal_input as AsalInput,
    ditambahkan_oleh: b.ditambahkan_oleh ?? null,
    teks_diarsipkan_pada: b.teks_diarsipkan_pada ?? null,
    ringkasan: {
      what: b.ringkasan?.what ?? "",
      who: b.ringkasan?.who ?? "",
      when: b.ringkasan?.when ?? "",
      where: b.ringkasan?.where ?? "",
      why: b.ringkasan?.why ?? "",
      how: b.ringkasan?.how ?? "",
      ringkasan_inti: b.ringkasan?.ringkasan_inti ?? "",
      model_versi: b.ringkasan?.model_versi ?? "",
      dihasilkan_pada: b.ringkasan?.dihasilkan_pada ?? b.tanggal_crawl,
    },
  };
}
