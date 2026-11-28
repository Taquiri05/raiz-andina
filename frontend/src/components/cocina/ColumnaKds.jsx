import { useEffect, useMemo, useRef } from "react";
import { ChefHat, ChevronDown, ClipboardList, ConciergeBell } from "lucide-react";
import { esPedidoAntiguoKds } from "@/utils/tiempoKds";
import { PedidoCard } from "./PedidoCard";

const ENCABEZADOS = {
  RECIBIDO: { icono: ClipboardList, descripcion: "Por iniciar preparación" },
  EN_PREPARACION: { icono: ChefHat, descripcion: "Pedidos que se están cocinando" },
  LISTO: { icono: ConciergeBell, descripcion: "Listos para entrega o recojo" },
};
export function ColumnaKds({ columna, pedidos, onAvanzar, idsEnVuelo, buscando }) {
  const esListo = columna.estado === "LISTO";
  const listaRef = useRef(null);
  const { icono: Icono, descripcion } = ENCABEZADOS[columna.estado];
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
      className="kds-columna"
      data-kds-estado={columna.estado}
      aria-labelledby={`kds-titulo-${columna.estado}`}
    >
      {/* div, no <header>: es el título de una columna, no un banner de
          página — con <header> el documento terminaría con 4 landmarks de
          header (este ×3 + el de la página), ambiguos para lectores de
          pantalla y para cualquier `page.locator("header")`. */}
      <div className="kds-columna-titulo">
        <Icono aria-hidden="true" />
        <div>
          <h2 id={`kds-titulo-${columna.estado}`}>{columna.titulo}</h2>
          <p>{descripcion}</p>
        </div>
        <span className="kds-columna-conteo">{activos.length}</span>
      </div>

      <div ref={listaRef} className="kds-lista" data-scroll-interno>
        {activos.length === 0 && antiguos.length === 0 ? (
          <p className="kds-sin-pedidos">{buscando ? "Sin coincidencias" : "Sin pedidos"}</p>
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
