import { redirect } from "next/navigation";
import KelolaAkun from "@/components/KelolaAkun";
import { periksaSesiServer } from "@/lib/sesi-server";

/**
 * Halaman Kelola Akun (peran admin saja). app/admin/layout.tsx sudah
 * menjamin ada sesi sah dengan peran pengelola ATAU admin sebelum sampai
 * ke sini (menolak "pengguna" dan yang belum login), guard di sini
 * mempersempit lagi khusus untuk halaman ini: pengelola boleh masuk
 * /admin, tapi TIDAK boleh masuk /admin/akun.
 */
export default async function AkunPage() {
  const hasil = await periksaSesiServer();

  // "tidak-masuk" dan "backend-mati" sudah ditangani admin/layout.tsx di
  // atas halaman ini; kalau sampai di sini, hasil pasti "ok" (redirect di
  // layout sudah menghentikan render sebelum sampai sini kalau tidak).
  // Cek eksplisit untuk peran pengelola tetap dilakukan di sini karena
  // layout hanya menolak "pengguna", bukan mempersempit ke admin saja.
  if (hasil.status !== "ok" || hasil.sesi.role !== "admin") {
    redirect("/admin");
  }

  return <KelolaAkun />;
}
