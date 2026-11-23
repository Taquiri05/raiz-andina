import { useEffect, useMemo, useRef } from "react";
import { ChevronDown } from "lucide-react";
import { esPedidoAntiguoKds } from "@/utils/tiempoKds";
import { PedidoCard } from "./PedidoCard";

// Color de acento propio de cada columna (franja superior y punto del contador).
const ACENTOS_COLUMNA = {
  RECIBIDO: "border-t-[var(--kds-oro)]",
  EN_PREPARACION: "border-t-[var(--ra-acento)]",
  LISTO: "border-t-[var(--kds-exito)]",
};
const PUNTOS_COLUMNA = {
  RECIBIDO: "bg-[var(--kds-oro)]",
  EN_PREPARACION: "bg-[var(--ra-acento)]",
  LISTO: "bg-[var(--kds-exito)]",
};

export function ColumnaKds({ columna, pedidos, onAvanzar, idsEnVuelo }) {
  const esListo = columna.estado === "LISTO";
  const listaRef = useRef(null);
  // Recibido y En preparación: el más viejo arriba. Listo: el que pasó a Listo más recientemente arriba.
  const { activos, antiguos } = useMemo(() => {
    const comparar = esListo
      ? (a, b) => (a.minutosEnEstado ?? 0) - (b.minutosEnEstado ?? 0)
      : (a, b) => (b.minutosTranscurridos ?? 0) - (a.minutosTranscurridos ?? 0);
    return {
      activos: pedidos.filter((p) => !esPedidoAntiguoKds(p)).sort(comparar),
      antiguos: pedidos.filter(esPedidoAntiguoKds).sort(comparar),
    };
  }, [pedidos, esListo]);

  // Cuando entra un pedido nuevo a Listo, la columna se muestra desde arriba; las otras columnas no se tocan.
  const primeroListo = esListo ? activos[0]?.id : null;
  useEffect(() => {
    if (primeroListo != null) listaRef.current?.scrollTo({ top: 0 });
  }, [primeroListo]);

  const tarjeta = (pedido) => (
    <PedidoCard
      key={pedido.id}
      pedido={pedido}
      siguienteEstado={columna.siguiente}
      onAvanzar={onAvanzar}
      avanzando={idsEnVuelo.has(pedido.id)}
    />
  );

  return (
    <section
      className={`flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden rounded-[12px] border border-t-8 border-[var(--kds-borde)] bg-[var(--kds-superficie)] shadow-[var(--ra-sombra-tarjeta)] ${ACENTOS_COLUMNA[columna.estado] || ""}`}
    >
      {/* div, no <header>: es el título de una columna, no un banner de
          página — con <header> el documento terminaría con 4 landmarks de
          header (este ×3 + el de la página), ambiguos para lectores de
          pantalla y para cualquier `page.locator("header")`. */}
      <div className="flex shrink-0 items-center justify-between gap-3 border-b border-[var(--kds-borde)] bg-[var(--kds-superficie)] px-5 py-4">
        <h2 className="flex items-center gap-2.5 font-display text-xl font-extrabold uppercase tracking-wide text-[var(--kds-texto)]">
          <span className={`h-3 w-3 shrink-0 rounded-full ${PUNTOS_COLUMNA[columna.estado] || ""}`} aria-hidden="true" />
          {columna.titulo}
        </h2>
        <span className="min-w-10 rounded-full border border-[var(--kds-borde)] bg-[var(--kds-tarjeta)] px-3 py-1 text-center text-lg font-extrabold tabular-nums text-[var(--kds-texto)]">
          {activos.length}
        </span>
      </div>

      <div ref={listaRef} className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
        {activos.length === 0 && antiguos.length === 0 ? (
          <p className="mt-10 text-center text-lg font-semibold text-[var(--kds-texto-suave)]">
            Sin pedidos
          </p>
        ) : (
          activos.map(tarjeta)
        )}

        {antiguos.length > 0 && (
          <details className="group rounded-[10px] border border-dashed border-[var(--kds-borde)]" data-antiguos-kds>
            <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-2 rounded-[10px] px-4 py-2 text-base font-bold text-[var(--kds-texto-suave)] focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--kds-foco)]">
              <span>Antiguos ({antiguos.length})</span>
              <ChevronDown className="h-5 w-5 transition-transform group-open:rotate-180" aria-hidden="true" />
            </summary>
            <div className="space-y-4 p-3">{antiguos.map(tarjeta)}</div>
          </details>
        )}
      </div>
    </section>
  );
}
