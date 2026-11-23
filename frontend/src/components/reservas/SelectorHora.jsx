import { formatearHora12 } from "@/utils/fechaHora";
import { cn } from "@/lib/utils";

/**
 * Selector de franjas de 12 horas («7:30 p. m.») en lugar del campo de hora de 24 h. Las franjas ya vienen filtradas
 * por el horario de la sede y la anticipación mínima; el valor que se envía sigue siendo «HH:MM».
 */
export function SelectorHora({ id, franjas, valor, onChange, vacio, "aria-describedby": describedBy, "aria-invalid": invalido }) {
  if (franjas.length === 0) {
    return (
      <p id={id} className="rounded-[10px] border border-brand-line bg-brand-cream px-4 py-3 text-base font-medium text-brand-ink">
        {vacio}
      </p>
    );
  }
  return (
    <div
      id={id}
      role="radiogroup"
      aria-label="Hora de la reserva"
      aria-describedby={describedBy}
      aria-invalid={invalido}
      className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4"
    >
      {franjas.map((franja) => {
        const elegida = valor === franja;
        return (
          <button
            key={franja}
            type="button"
            role="radio"
            aria-checked={elegida}
            data-hora-slot={franja}
            onClick={() => onChange(franja)}
            className={cn(
              "min-h-12 rounded-[10px] border-2 px-3 text-base font-bold tabular-nums transition-colors focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold",
              elegida
                ? "border-brand-brick bg-brand-brick text-brand-surface"
                : "border-brand-field bg-brand-surface text-brand-ink hover:border-brand-brick hover:bg-brand-cream"
            )}
          >
            {formatearHora12(franja)}
          </button>
        );
      })}
    </div>
  );
}
