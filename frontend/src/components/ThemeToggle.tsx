"use client";

import { useTema, type Tema } from "@/lib/theme";

const OPSI: { nilai: Tema; label: string; ikon: string }[] = [
  { nilai: "sistem", label: "Sistem", ikon: "◐" },
  { nilai: "terang", label: "Terang", ikon: "☀" },
  { nilai: "gelap", label: "Gelap", ikon: "☾" },
];

export default function ThemeToggle() {
  const { tema, setTema } = useTema();

  return (
    <div
      role="radiogroup"
      aria-label="Pilih tema tampilan"
      className="neu-in flex items-center gap-0.5 p-1"
    >
      {OPSI.map((o) => (
        <button
          key={o.nilai}
          type="button"
          role="radio"
          aria-checked={tema === o.nilai}
          title={o.label}
          onClick={() => setTema(o.nilai)}
          data-active={tema === o.nilai ? "true" : "false"}
          className="neu-press cursor-pointer rounded-[10px] px-2.5 py-1.5 text-xs text-[var(--ink-soft)] data-[active=true]:bg-[var(--surface)] data-[active=true]:text-[var(--accent-text)] data-[active=true]:shadow-[2px_2px_6px_var(--shadow-dark),-2px_-2px_6px_var(--shadow-light)]"
        >
          <span aria-hidden className="text-sm leading-none">
            {o.ikon}
          </span>
          <span className="sr-only">{o.label}</span>
        </button>
      ))}
    </div>
  );
}
