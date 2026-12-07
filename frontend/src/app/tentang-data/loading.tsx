// Rangka muat untuk halaman Tentang Data.
function Rangka({ tinggi }: { tinggi: string }) {
  return (
    <div
      className={`animate-pulse rounded-[18px] bg-[var(--surface-sunken)] ${tinggi}`}
    />
  );
}

export default function Memuat() {
  return (
    <div className="flex flex-col gap-8 sm:gap-10">
      <div className="neu p-5 sm:p-8">
        <Rangka tinggi="h-4 w-24" />
        <Rangka tinggi="mt-2 h-8 w-56" />
        <Rangka tinggi="mt-3 h-4 w-96" />
        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Rangka key={i} tinggi="h-16" />
          ))}
        </div>
      </div>

      {Array.from({ length: 4 }).map((_, i) => (
        <section key={i} className="border-t border-[var(--shadow-dark)]/40 pt-8">
          <Rangka tinggi="h-6 w-48" />
          <Rangka tinggi="mt-4 h-32" />
        </section>
      ))}
    </div>
  );
}
