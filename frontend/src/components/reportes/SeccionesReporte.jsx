import { useId } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import {
  ORDENES_PRODUCTOS, anchoRelativo, dinero, etiquetaHora, etiquetaModalidad, horasPico, porcentajeTexto,
  tramoHoras,
} from "@/utils/reportesVentas";

const TABLA = "w-full text-left text-base";
const CABECERA = "bg-brand-table text-sm font-semibold uppercase tracking-[0.04em] text-brand-ink";
const REGION = "min-w-0 overflow-x-auto p-0 focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-offset-2";

/** Barra comparativa horizontal: su largo es relativo al mayor valor de la serie y el valor siempre va en texto. */
function Barra({ valor, maximo, etiqueta }) {
  return (
    <div className="h-3 w-full min-w-[72px] overflow-hidden rounded-full border border-brand-line bg-brand-cream" aria-hidden="true" data-barra={etiqueta}>
      <div className="h-full rounded-full bg-brand-accent" style={{ width: `${anchoRelativo(valor, maximo)}%` }} />
    </div>
  );
}

/** Tabla con región desplazable accesible (solo para columnas que no caben en móvil, nunca el gráfico). */
function TablaSeccion({ titulo, descripcion, cabeceras, children, nota }) {
  return (
    <Card className="min-w-0">
      <CardHeader><CardTitle>{titulo}</CardTitle></CardHeader>
      {nota && <p className="px-4 pb-2 text-base text-brand-muted">{nota}</p>}
      <CardContent role="region" tabIndex={0} data-scroll-interno aria-label={`Tabla: ${descripcion}`} className={REGION}>
        <table className={TABLA}>
          <caption className="sr-only">{descripcion}</caption>
          <thead className={CABECERA}>
            <tr>{cabeceras.map(([texto, derecha]) => <th key={texto} scope="col" className={`px-4 py-3 ${derecha ? "text-right" : ""}`}>{texto}</th>)}</tr>
          </thead>
          <tbody>{children}</tbody>
        </table>
      </CardContent>
    </Card>
  );
}

const CELDA = "px-4 py-3";
const NUM = "px-4 py-3 text-right tabular-nums";

export function VentasPorSede({ filas }) {
  const maximo = Math.max(...filas.map((f) => Number(f.monto)), 0);
  return (
    <TablaSeccion
      titulo="Ventas por sede"
      descripcion="Ventas por sede con ventas netas, pedidos, ticket promedio y porcentaje del total"
      cabeceras={[["Sede"], ["Ventas netas", true], ["Pedidos", true], ["Ticket promedio", true], ["% del total", true], ["Comparación"]]}
    >
      {filas.map((fila) => (
        <tr key={fila.sede_id} className="border-t border-brand-line" data-sede-fila={fila.nombre}>
          <td className={CELDA}>
            {fila.nombre}
            {!fila.activa && <span className="ml-2 rounded border border-brand-line bg-brand-surface px-2 py-0.5 text-sm text-brand-ink">Inactiva</span>}
          </td>
          <td className={NUM}>{dinero(fila.monto)}</td>
          <td className={NUM}>{fila.cantidad}</td>
          <td className={NUM}>{dinero(fila.ticket_promedio)}</td>
          <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
          <td className={CELDA}><Barra valor={fila.monto} maximo={maximo} etiqueta={fila.nombre} /></td>
        </tr>
      ))}
    </TablaSeccion>
  );
}

export function VentasPorHora({ filas }) {
  const visibles = tramoHoras(filas);
  const maximo = Math.max(...visibles.map((f) => Number(f.monto)), 0);
  const pico = new Set(horasPico(filas));
  return (
    <TablaSeccion
      titulo="Ventas por hora del día"
      descripcion="Ventas por hora del día, hora de Lima"
      nota={pico.size ? `Horas pico: ${[...pico].sort((a, b) => a - b).map(etiquetaHora).join(", ")} (hora de Lima).` : "Hora de Lima."}
      cabeceras={[["Hora"], ["Ventas netas", true], ["Pedidos", true], ["% del total", true], ["Comparación"]]}
    >
      {visibles.map((fila) => (
        <tr key={fila.hora} className="border-t border-brand-line" data-hora-fila={fila.hora}>
          <td className={CELDA}>
            {etiquetaHora(fila.hora)}
            {pico.has(fila.hora) && <span className="ml-2 rounded border border-brand-line bg-brand-surface px-2 py-0.5 text-sm text-brand-ink">Hora pico</span>}
          </td>
          <td className={NUM}>{dinero(fila.monto)}</td>
          <td className={NUM}>{fila.cantidad}</td>
          <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
          <td className={CELDA}><Barra valor={fila.monto} maximo={maximo} etiqueta={`hora-${fila.hora}`} /></td>
        </tr>
      ))}
    </TablaSeccion>
  );
}

export function VentasPorModalidad({ filas }) {
  const maximo = Math.max(...filas.map((f) => Number(f.monto)), 0);
  return (
    <TablaSeccion
      titulo="Ventas por modalidad"
      descripcion="Ventas por modalidad: delivery, recojo y en mesa"
      cabeceras={[["Modalidad"], ["Ventas netas", true], ["Pedidos", true], ["% del total", true], ["Comparación"]]}
    >
      {filas.map((fila) => (
        <tr key={fila.modalidad} className="border-t border-brand-line" data-modalidad-fila={fila.modalidad}>
          <td className={CELDA}>{etiquetaModalidad(fila.modalidad)}</td>
          <td className={NUM}>{dinero(fila.monto)}</td>
          <td className={NUM}>{fila.cantidad}</td>
          <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
          <td className={CELDA}><Barra valor={fila.monto} maximo={maximo} etiqueta={fila.modalidad} /></td>
        </tr>
      ))}
    </TablaSeccion>
  );
}

export function TablaMetodos({ filas }) {
  return (
    <TablaSeccion
      titulo="Por método de pago"
      descripcion="Ventas por método de pago"
      cabeceras={[["Método"], ["Pedidos", true], ["Monto", true], ["% del total", true]]}
    >
      {filas.map((fila) => (
        <tr key={fila.metodo} className="border-t border-brand-line">
          <td className={CELDA}>{fila.metodo}</td>
          <td className={NUM}>{fila.cantidad}</td>
          <td className={NUM}>{dinero(fila.monto)}</td>
          <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
        </tr>
      ))}
    </TablaSeccion>
  );
}

/** Top 10 de productos. El orden (monto o unidades) lo resuelve el servidor para que el top sea el correcto. */
export function TablaProductos({ filas, orden, onOrden, cargando }) {
  const idSelector = useId();
  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <CardTitle>Productos más vendidos</CardTitle>
          <label htmlFor={idSelector} className="flex items-center gap-2 text-base font-semibold text-brand-ink">
            Ordenar por
            <select
              id={idSelector}
              value={orden}
              disabled={cargando}
              onChange={(e) => onOrden(e.target.value)}
              className="min-h-11 rounded-[10px] border border-brand-field bg-brand-surface px-3 text-base font-medium focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-offset-2"
            >
              {ORDENES_PRODUCTOS.map((o) => <option key={o.clave} value={o.clave}>{o.etiqueta}</option>)}
            </select>
          </label>
        </div>
      </CardHeader>
      <p className="px-4 pb-2 text-base text-brand-muted">Top 10 del periodo.</p>
      <CardContent role="region" tabIndex={0} data-scroll-interno aria-label="Tabla: productos más vendidos" className={REGION}>
        <table className={TABLA}>
          <caption className="sr-only">Productos más vendidos, top 10, ordenados por {orden === "unidades" ? "unidades" : "monto"}</caption>
          <thead className={CABECERA}>
            <tr>
              <th scope="col" className="px-4 py-3">Producto</th>
              <th scope="col" className="px-4 py-3 text-right">Unidades</th>
              <th scope="col" className="px-4 py-3 text-right">Subtotal</th>
              <th scope="col" className="px-4 py-3 text-right">% de las ventas</th>
            </tr>
          </thead>
          <tbody>
            {filas.map((fila) => (
              <tr key={fila.producto_id ?? fila.nombre} className="border-t border-brand-line">
                <td className={CELDA}>{fila.nombre}</td>
                <td className={NUM}>{fila.unidades}</td>
                <td className={NUM}>{dinero(fila.subtotal)}</td>
                <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </CardContent>
    </Card>
  );
}

