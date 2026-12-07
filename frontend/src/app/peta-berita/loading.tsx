// Rangka muat untuk halaman Peta Berita. Kelas grid di sini SENGAJA disalin
// persis dari components/PetaBerita.tsx supaya rangka dan tata letak asli
// menempati ruang yang identik, tidak ada pergeseran tata letak (layout
// shift) saat data sungguhan datang menggantikannya.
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
      {/* FilterBar */}
      <div className="neu flex flex-wrap items-center gap-3 p-4 sm:p-5">
        <Rangka tinggi="h-8 w-64" />
        <Rangka tinggi="h-8 w-56" />
        <Rangka tinggi="h-8 w-40" />
      </div>

      <div className="grid gap-4 sm:gap-6 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        {/* Kartu peta */}
        <div className="neu overflow-hidden">
          <div className="p-4 pb-0 sm:p-5 sm:pb-0">
            <Rangka tinggi="h-6 w-72" />
          </div>
          <div className="h-[320px] w-full p-4 sm:h-[440px] md:h-[540px]">
            <Rangka tinggi="h-full w-full" />
          </div>
          <div className="grid grid-cols-2 gap-2.5 p-4 pt-0 sm:grid-cols-4 sm:gap-3 sm:p-5 sm:pt-0">
            {Array.from({ length: 4 }).map((_, i) => (
              <Rangka key={i} tinggi="h-16" />
            ))}
          </div>
        </div>

        {/* Kartu daftar berita */}
        <div className="neu p-4 sm:p-5">
          <Rangka tinggi="h-6 w-40" />
          <div className="mt-4 flex flex-col gap-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <Rangka key={i} tinggi="h-24" />
            ))}
          </div>
        </div>
      </div>

      {/* Ringkasan berita */}
      <div className="neu p-4 sm:p-5">
        <Rangka tinggi="h-6 w-48" />
        <Rangka tinggi="mt-4 h-40" />
      </div>

      {/* Chart pendukung */}
      <div className="grid gap-4 sm:gap-6 lg:grid-cols-3">
        <div className="neu p-4 sm:p-5 lg:col-span-2">
          <Rangka tinggi="h-6 w-56" />
          <Rangka tinggi="mt-4 h-40" />
        </div>
        <div className="neu p-4 sm:p-5">
          <Rangka tinggi="h-6 w-40" />
          <Rangka tinggi="mt-4 h-40" />
        </div>
      </div>

      <div className="neu p-4 sm:p-5">
        <Rangka tinggi="h-6 w-48" />
        <Rangka tinggi="mt-4 h-56" />
      </div>
    </div>
  );
}
