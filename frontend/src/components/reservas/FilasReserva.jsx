import { Armchair, CalendarDays, Clock, MapPin, UserRound, Users, UtensilsCrossed } from "lucide-react";

const ICONOS = { sede: MapPin, fecha: CalendarDays, hora: Clock, nombre: UserRound, personas: Users, tipo: UtensilsCrossed, mesa: Armchair };

/**
 * Resumen de una reserva en filas con icono (las de `filasResumen`, que traen `clave`): etiqueta pequeña arriba, dato
 * destacado abajo y una línea de apoyo opcional. Las filas sin valor no se dibujan.
 */
export function FilasReserva({ filas }) {
  return (
    <dl className="divide-y divide-brand-line rounded-xl border border-brand-line bg-brand-surface text-left" data-resumen-reserva>
      {filas
        .filter((fila) => fila.valor !== null && fila.valor !== undefined && fila.valor !== "")
        .map(({ clave, icono, etiqueta, valor, apoyo }) => {
          const Icono = icono || ICONOS[clave] || CalendarDays;
          return (
            // Un <dl> solo admite <dt>/<dd> como hijos directos del grupo: el icono va dentro del <dt> y los datos se alinean debajo.
            <div key={clave || etiqueta} className="min-w-0 px-4 py-3.5">
              <dt className="flex items-center gap-3 text-sm font-semibold text-brand-muted">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-brand-cream text-brand-brick">
                  <Icono className="h-5 w-5" aria-hidden="true" />
                </span>
                {etiqueta}
              </dt>
              <dd className="break-words pl-[3.25rem] text-lg font-bold text-brand-ink">{valor}</dd>
              {apoyo && <dd className="pl-[3.25rem] text-sm text-brand-muted">{apoyo}</dd>}
            </div>
          );
        })}
    </dl>
  );
}
