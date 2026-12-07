// Rangka muat untuk halaman Monitoring ("/"). Next.js membungkus page.tsx
// dengan <Suspense> memakai berkas ini secara otomatis, jadi TopBar dan
// footer di root layout tetap tergambar dan interaktif selagi data
// laporan mingguan/tren negara masih diambil di server (langkah 4j,
// perombakan rute 1 September 2026, dulu tidak ada loading.tsx sama
// sekali, sehingga navigasi terasa "seperti macet" sampai fetch selesai).
function Rangka({ tinggi }: { tinggi: string }) {
  return (
    <div
      className={`animate-pulse rounded-[18px] bg-[var(--surface-sunken)] ${tinggi}`}
    />
  );
}

export default function Memuat() {
  return (
    <div className="flex flex-col gap-4 sm:gap-6">
      <div className="flex flex-col gap-3 sm:gap-4">
        <div className="neu p-4 sm:p-5">
          <Rangka tinggi="h-6 w-64" />
          <div className="mt-4 flex flex-wrap gap-1.5">
            {Array.from({ length: 6 }).map((_, i) => (
              <Rangka key={i} tinggi="h-8 w-24" />
            ))}
          </div>
          <div className="mt-5 grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
            <Rangka tinggi="h-48" />
            <Rangka tinggi="h-48" />
          </div>
          <div className="my-5 border-t border-[var(--shadow-dark)]/40" />
          <div className="grid gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
            <Rangka tinggi="h-40" />
            <Rangka tinggi="h-40" />
          </div>
        </div>
        <div className="neu p-4 sm:p-5">
          <Rangka tinggi="h-6 w-48" />
          <div className="mt-4 flex flex-col gap-3">
            {Array.from({ length: 4 }).map((_, i) => (
              <Rangka key={i} tinggi="h-24" />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
