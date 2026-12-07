/**
 * Penerus khusus untuk unduhan Word (.docx) draf lampiran laporan mingguan.
 *
 * TERPISAH dari /api/teruskan/[...jalur]/route.ts, pola dan alasan SAMA
 * PERSIS dengan /api/laporan-pdf/[periode]/route.ts (biner, bukan JSON) --
 * lihat komentar di sana. Backend sendiri yang menegakkan peran pengelola/
 * admin (403 untuk peran lain); route ini sekadar meneruskan status itu
 * apa adanya, tidak menduplikasi pemeriksaan peran di sisi Next.js.
 */

import { NextResponse, type NextRequest } from "next/server";
import { ambilTokenServer } from "@/lib/sesi-server";

const BASIS_BACKEND =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export async function GET(
  _req: NextRequest,
  { params }: { params: Promise<{ periode: string }> },
) {
  const { periode } = await params;
  const token = await ambilTokenServer();
  if (!token) {
    return NextResponse.json(
      { detail: "Sesi tidak sah atau sudah berakhir. Silakan masuk kembali." },
      { status: 401 },
    );
  }

  let res: Response;
  try {
    res = await fetch(`${BASIS_BACKEND}/api/mingguan/${periode}/docx`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
  } catch {
    return NextResponse.json(
      { detail: `Tidak dapat menghubungi backend di ${BASIS_BACKEND}. Pastikan API sedang berjalan.` },
      { status: 502 },
    );
  }

  if (!res.ok) {
    const teks = await res.text();
    return new NextResponse(teks, {
      status: res.status,
      headers: { "Content-Type": res.headers.get("Content-Type") ?? "application/json" },
    });
  }

  const badan = await res.arrayBuffer();
  return new NextResponse(badan, {
    status: 200,
    headers: {
      "Content-Type":
        res.headers.get("Content-Type") ??
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      "Content-Disposition":
        res.headers.get("Content-Disposition") ??
        `attachment; filename="laporan-mingguan-${periode}.docx"`,
    },
  });
}
