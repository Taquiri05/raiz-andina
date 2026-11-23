import { Star } from "lucide-react";
import { cn } from "@/lib/utils";

/** Promedio y total de calificaciones (solo lectura): el número va en TEXTO, no solo en estrellas. */
export function PromedioEstrellas({ promedio = 0, total = 0 }) {
  if (!total) {
    return <p className="text-xs text-brand-muted" data-sin-calificaciones>Sin calificaciones</p>;
  }
  const llenas = Math.round(promedio);
  return (
    <p
      className="flex items-center gap-1 text-xs text-brand-ink"
      data-promedio={promedio}
      aria-label={`Calificación ${promedio.toFixed(1)} de 5, ${total} ${total === 1 ? "opinión" : "opiniones"}`}
    >
      <span aria-hidden="true" className="flex">
        {[1, 2, 3, 4, 5].map((n) => (
          <Star key={n} className={cn("h-3.5 w-3.5", n <= llenas ? "fill-brand-orange text-brand-orange" : "text-brand-wood")} />
        ))}
      </span>
      <span aria-hidden="true">
        {promedio.toFixed(1)} ({total})
      </span>
    </p>
  );
}

/** Control para calificar de 1 a 5 (solo quien compró el plato): botones con etiqueta, usables con el teclado. */
export function CalificarEstrellas({ nombre, actual, onCalificar }) {
  return (
    <div role="group" aria-label={`Tu calificación de ${nombre}`} className="flex items-center gap-0.5" data-calificar>
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          onClick={() => onCalificar(n)}
          aria-pressed={actual === n}
          aria-label={`Calificar ${nombre} con ${n} ${n === 1 ? "estrella" : "estrellas"}`}
          data-estrella={n}
          className="flex h-9 w-9 items-center justify-center rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange"
        >
          <Star className={cn("h-5 w-5", actual && n <= actual ? "fill-brand-orange text-brand-orange" : "text-brand-wood")} aria-hidden="true" />
        </button>
      ))}
    </div>
  );
}
