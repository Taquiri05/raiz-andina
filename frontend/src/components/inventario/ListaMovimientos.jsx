import { Link } from "react-router-dom";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { cantidadConUnidad, cantidadConSigno } from "@/utils/inventario";
import { agruparPorDia, partesMotivo, rutaPedido } from "@/utils/movimientos";
import { estiloTipo, TIPOS_MOVIMIENTO } from "@/utils/tiposMovimiento";
import { formatearSoles } from "@/utils/costos";

// En móvil cada movimiento es una tarjeta «rótulo valor» (sin desplazamiento horizontal ni tabla cortada).
const CELDA =
  "px-4 py-3 align-top max-sm:flex max-sm:items-baseline max-sm:gap-3 max-sm:px-3 max-sm:py-1.5 max-sm:before:shrink-0 max-sm:before:font-semibold max-sm:before:text-brand-muted max-sm:before:content-[attr(data-label)]";

export function EtiquetaTipo({ tipo }) {
  const t = TIPOS_MOVIMIENTO[tipo];
  return (
    <span className="inline-flex items-center whitespace-nowrap rounded-md border px-3 py-1.5 text-sm font-bold leading-none" style={estiloTipo(tipo)} data-tipo-movimiento={tipo}>
      {t ? t.etiqueta : tipo}
    </span>
  );
}

function Motivo({ movimiento }) {
  return (
    <span className="text-brand-muted">
      {partesMotivo(movimiento).map((p, i) =>
        p.codigo ? (
          <Link key={i} to={rutaPedido(p.pedidoId)} className="font-bold text-brand-brick underline underline-offset-2 hover:text-brand-brick-light focus-visible:outline focus-visible:outline-2" data-enlace-pedido={p.codigo}>
            {p.codigo}
          </Link>
        ) : (
          <span key={i}>{p.texto}</span>
        )
      )}
    </span>
  );
}

/**
 * Lista de movimientos agrupada por día («Hoy», «Ayer», «15/11/2026»). Con `mostrarInsumo` incluye la columna del insumo
 * (sección general); sin ella es el kardex de un solo insumo. `unidades` indexa la unidad por insumo cuando el movimiento no la trae.
 */
export function ListaMovimientos({ items, hoyISO, mostrarInsumo = true, mostrarCosto = false, etiqueta = "Movimientos" }) {
  const grupos = agruparPorDia(items, hoyISO);
  const columnas = 6 + (mostrarInsumo ? 1 : 0) + (mostrarCosto ? 1 : 0);
  return (
    <div role="region" data-scroll-interno tabIndex={0} aria-label={`${etiqueta}; desplázate horizontalmente para ver todas las columnas`} className="overflow-x-auto rounded-xl border border-brand-line bg-brand-surface shadow-card focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-offset-2">
      <table className="w-full text-base sm:min-w-[52rem] max-sm:block">
        <thead className="bg-brand-table text-left text-sm text-brand-ink max-sm:hidden">
          <tr>
            <th className="px-4 py-3">Fecha y hora</th>
            {mostrarInsumo && <th className="px-4 py-3">Insumo</th>}
            <th className="px-4 py-3">Tipo</th>
            <th className="px-4 py-3">Cantidad</th>
            <th className="px-4 py-3">Saldo después</th>
            {mostrarCosto && <th className="px-4 py-3">Valor</th>}
            <th className="px-4 py-3">Motivo</th>
            <th className="px-4 py-3">Responsable</th>
          </tr>
        </thead>
        {grupos.map((g) => (
          <tbody key={g.dia || "sin-fecha"} className="max-sm:block max-sm:space-y-3 max-sm:p-3" data-dia={g.dia}>
            <tr className="max-sm:block">
              <th colSpan={columnas} scope="colgroup" className="border-t border-brand-line bg-brand-cream px-4 py-2 text-left text-sm font-extrabold uppercase tracking-wide text-brand-ink max-sm:block max-sm:rounded-md max-sm:border-0 max-sm:px-3" data-separador-dia>
                {g.etiqueta}
              </th>
            </tr>
            {g.items.map((m) => (
              <tr key={m.id} className="border-t border-brand-line hover:bg-brand-table max-sm:block max-sm:rounded-[10px] max-sm:border max-sm:py-1" data-movimiento={m.id}>
                <td data-label="Fecha y hora" className={CELDA + " whitespace-nowrap"}>{formatearFechaHora12(m.created_at)}</td>
                {mostrarInsumo && <td data-label="Insumo" className={CELDA + " font-semibold text-brand-ink"}>{m.insumo}</td>}
                <td data-label="Tipo" className={CELDA}><EtiquetaTipo tipo={m.tipo} /></td>
                <td data-label="Cantidad" className={CELDA + " font-bold tabular-nums " + (Number(m.cantidad) < 0 ? "text-brand-error" : "text-brand-success")}>
                  {cantidadConSigno(m.cantidad, m.unidad)}
                </td>
                <td data-label="Saldo después" className={CELDA + " tabular-nums text-brand-ink"}>{cantidadConUnidad(m.stock_resultante, m.unidad)}</td>
                {mostrarCosto && <td data-label="Valor" className={CELDA + " tabular-nums text-brand-ink"}>{formatearSoles(m.saldo_valorizado)}</td>}
                <td data-label="Motivo" className={CELDA}><Motivo movimiento={m} /></td>
                <td data-label="Responsable" className={CELDA + " text-brand-ink"}>{m.responsable || "Sistema"}</td>
              </tr>
            ))}
          </tbody>
        ))}
      </table>
    </div>
  );
}
