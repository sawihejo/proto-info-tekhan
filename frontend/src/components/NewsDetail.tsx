"use client";

import { useState } from "react";
import type { Berita } from "@/lib/types";
import {
  LABEL_BENTUK,
  labelKlasifikasiOperasi,
  labelPrediksiAsli,
  negaraByKode,
  prediksiAiBerbeda,
} from "@/lib/mock-data";
import { BadgeAsal, Tag } from "./ui";

const UNSUR: { k: keyof Berita["ringkasan"]; label: string }[] = [
  { k: "what", label: "What" },
  { k: "who", label: "Who" },
  { k: "when", label: "When" },
  { k: "where", label: "Where" },
  { k: "why", label: "Why" },
  { k: "how", label: "How" },
];

export default function NewsDetail({ berita }: { berita: Berita | null }) {
  const [buka, setBuka] = useState(false);

  if (!berita) {
    return (
      <div className="neu-in flex h-full min-h-[260px] flex-col items-center justify-center gap-2 px-8 text-center">
        <div className="neu-sm mb-1 flex h-11 w-11 items-center justify-center rounded-full text-lg">
          ✦
        </div>
        <p className="text-sm font-medium">Belum ada berita dipilih</p>
        <p className="max-w-sm text-xs text-[var(--ink-soft)]">
          Pilih berita di daftar, atau klik negara pada peta untuk memfokuskan
          wilayah, lalu ringkasannya tampil di sini.
        </p>
      </div>
    );
  }

  const mitra = berita.negara_terlibat.map((k) => negaraByKode(k).nama);

  return (
    <div key={berita.id} className="rise flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-1.5">
        <Tag>{negaraByKode(berita.negara_kode).nama}</Tag>
        {mitra.length > 0 && <Tag>↔ {mitra.join(", ")}</Tag>}
        <Tag>{labelKlasifikasiOperasi(berita)}</Tag>
        <Tag>{LABEL_BENTUK[berita.bentuk]}</Tag>
        <BadgeAsal asal={berita.asal_input} />
      </div>

      <h3 className="mt-3 text-lg leading-snug font-semibold tracking-tight">
        {berita.judul}
      </h3>

      <p className="mt-1 text-xs text-[var(--ink-soft)]">
        {berita.nama_media} · {berita.tier} · terbit{" "}
        {new Date(berita.tanggal_terbit).toLocaleDateString("id-ID", {
          dateStyle: "long",
        })}{" "}
        · bahasa {berita.bahasa.toUpperCase()}
        {berita.ditambahkan_oleh && ` · diinput oleh ${berita.ditambahkan_oleh}`}
      </p>

      {/* Teks utama: ringkasan paragraf padu (bukan daftar 5W1H) */}
      <div className="neu-in mt-5 p-5">
        <p className="label-xs mb-2">Ringkasan</p>
        <p className="text-sm leading-[1.75] text-[var(--ink)]">
          {berita.ringkasan.ringkasan_inti}
        </p>
      </div>

      {/* Rincian unsur, sekunder, untuk keperluan evaluasi rubrik */}
      <button
        type="button"
        onClick={() => setBuka((v) => !v)}
        data-active={buka ? "true" : "false"}
        className="neu-flat neu-press mt-4 w-fit cursor-pointer rounded-full px-4 py-2 text-xs font-medium text-[var(--ink-soft)]"
      >
        {buka ? "Sembunyikan" : "Tampilkan"} rincian unsur 5W1H
        <span className="ml-1.5 text-[15px]">{buka ? "▲" : "▼"}</span>
      </button>

      {buka && (
        <div className="rise mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {UNSUR.map(({ k, label }) => (
            <div key={label} className="neu-in p-3.5">
              <p className="label-xs">{label}</p>
              <p className="mt-1 text-[17px] leading-relaxed">
                {berita.ringkasan[k]}
              </p>
            </div>
          ))}
        </div>
      )}

      {berita.entitas.length > 0 && (
        <div className="mt-4">
          <p className="label-xs mb-2">Entitas alutsista terdeteksi</p>
          <div className="flex flex-wrap gap-1.5">
            {berita.entitas.map((e) => (
              <Tag key={e}>{e}</Tag>
            ))}
          </div>
        </div>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-[color:var(--shadow-dark)]/30 pt-4">
        <a
          href={berita.url}
          target="_blank"
          rel="noopener noreferrer"
          className="neu-flat neu-press cursor-pointer rounded-full px-4 py-2 text-xs font-semibold text-[var(--accent-text)]"
        >
          Buka sumber asli ↗
        </a>
        <span className="neu-in rounded-full px-3 py-1.5 text-[15px] tabular-nums text-[var(--ink-soft)]">
          {prediksiAiBerbeda(berita)
            ? `prediksi AI: ${labelPrediksiAsli(berita)} (${berita.confidence.toFixed(2)})`
            : `confidence klasifikasi ${berita.confidence.toFixed(2)}`}
        </span>
        <p className="text-[15px] leading-relaxed text-[var(--ink-faint)]">
          Ringkasan dihasilkan AI ({berita.ringkasan.model_versi}), bukan
          laporan resmi/intelijen. Tanggal crawl:{" "}
          {new Date(berita.tanggal_crawl).toLocaleDateString("id-ID")}.
        </p>
      </div>

      {berita.teks_diarsipkan_pada && (
        <p className="neu-in mt-3 px-4 py-2.5 text-[15px] leading-relaxed text-[var(--ink-soft)]">
          Teks asli artikel ini sudah diarsipkan (kebijakan retensi data,
          lihat halaman Tentang Data), ringkasan di atas tetap tersimpan
          apa adanya, buka tautan sumber untuk membaca teks lengkapnya.
        </p>
      )}
    </div>
  );
}
