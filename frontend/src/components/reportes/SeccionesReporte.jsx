import { useId } from "react";
import { Banknote, Clock, CreditCard, Layers, ReceiptText, Smartphone, Store, Trophy } from "lucide-react";
import { METODOS_PAGO } from "@/utils/constants";
import {
  ORDENES_PRODUCTOS, anchoRelativo, dinero, etiquetaHora, etiquetaModalidad, horasPico, porcentajeTexto,
  tramoHoras,
} from "@/utils/reportesVentas";

const TABLA = "reporte-tabla";
const REGION = "reporte-tabla-region";

/** Barra comparativa horizontal: su largo es relativo al mayor valor de la serie y el valor siempre va en texto. */
function Barra({ valor, maximo, etiqueta }) {
  return (
    <div className="reporte-barra" aria-hidden="true" data-barra={etiqueta}>
      <div style={{ width: `${anchoRelativo(valor, maximo)}%` }} />
    </div>
  );
}

/** Tabla con región desplazable accesible (solo para columnas que no caben en móvil, nunca el gráfico). */
function TablaSeccion({ icono: Icono, titulo, descripcion, cabeceras, children, nota, grafico, control }) {
  return (
    <section className="reporte-panel">
      <div className="reporte-panel-cabecera">
        <h3><Icono aria-hidden="true" /> {titulo}</h3>
        {control}
      </div>
      {nota && <p className="reporte-nota reporte-nota-panel">{nota}</p>}
      <div className={grafico ? "reporte-con-dona" : undefined}>
        {grafico}
        <div role="region" tabIndex={0} data-scroll-interno aria-label={`Tabla: ${descripcion}`} className={REGION}>
          <table className={TABLA}>
            <caption className="sr-only">{descripcion}</caption>
            <thead>
              <tr>{cabeceras.map(([texto, derecha]) => <th key={texto} scope="col" className={derecha ? "text-right" : undefined}>{texto}</th>)}</tr>
            </thead>
            <tbody>{children}</tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

const NUM = "reporte-cifra";

export function VentasPorSede({ filas }) {
  const maximo = Math.max(...filas.map((f) => Number(f.monto)), 0);
  return (
    <TablaSeccion
      icono={Store}
      titulo="Ventas por sede"
      descripcion="Ventas por sede con ventas netas, pedidos, ticket promedio y porcentaje del total"
      cabeceras={[["Sede"], ["Ventas netas", true], ["Pedidos", true], ["Ticket promedio", true], ["% del total", true], ["Comparación"]]}
    >
      {filas.map((fila) => (
        <tr key={fila.sede_id} className="border-t border-brand-line" data-sede-fila={fila.nombre}>
          <td>
            {fila.nombre}
            {!fila.activa && <span className="reporte-tabla-etiqueta rounded border border-brand-line bg-brand-surface px-2 py-0.5">Inactiva</span>}
          </td>
          <td className={NUM}>{dinero(fila.monto)}</td>
          <td className={NUM}>{fila.cantidad}</td>
          <td className={NUM}>{dinero(fila.ticket_promedio)}</td>
          <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
          <td><Barra valor={fila.monto} maximo={maximo} etiqueta={fila.nombre} /></td>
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
      icono={Clock}
      titulo="Ventas por hora del día"
      descripcion="Ventas por hora del día, hora de Lima"
      nota={pico.size ? `Horas pico: ${[...pico].sort((a, b) => a - b).map(etiquetaHora).join(", ")} (hora de Lima).` : "Hora de Lima."}
      cabeceras={[["Hora"], ["Ventas netas", true], ["Pedidos", true], ["% del total", true], ["Comparación"]]}
    >
      {visibles.map((fila) => (
        <tr key={fila.hora} className="border-t border-brand-line" data-hora-fila={fila.hora}>
          <td>
            {etiquetaHora(fila.hora)}
            {pico.has(fila.hora) && <span className="reporte-tabla-etiqueta rounded border border-brand-line bg-brand-surface px-2 py-0.5">Hora pico</span>}
          </td>
          <td className={NUM}>{dinero(fila.monto)}</td>
          <td className={NUM}>{fila.cantidad}</td>
          <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
          <td><Barra valor={fila.monto} maximo={maximo} etiqueta={`hora-${fila.hora}`} /></td>
        </tr>
      ))}
    </TablaSeccion>
  );
}

const COLORES_MODALIDAD = { EN_MESA: "#a4461b", DELIVERY: "#d89828", RECOJO: "#5d733a" };
const colorModalidad = (modalidad) => COLORES_MODALIDAD[modalidad] ?? "#806650";

export function VentasPorModalidad({ filas }) {
  const total = filas.reduce((suma, fila) => suma + Number(fila.monto), 0);
  const dibujar = total > 0 && filas.every((fila) => Number(fila.monto) >= 0);
  let inicio = 0;
  const segmentos = dibujar ? filas.filter((fila) => Number(fila.monto) > 0).map(({ monto, modalidad }) => {
    const fin = inicio + Number(monto) / total * 100;
    const segmento = `${colorModalidad(modalidad)} ${inicio}% ${fin}%`;
    inicio = fin;
    return segmento;
  }) : [];
  return (
    <TablaSeccion
      icono={Layers}
      titulo="Ventas por modalidad"
      descripcion="Ventas por modalidad: delivery, recojo y en mesa"
      cabeceras={[["Modalidad"], ["Ventas netas", true], ["Pedidos", true], ["% del total", true]]}
      grafico={dibujar && (
        <div className="reporte-dona" aria-hidden="true" style={{ background: `conic-gradient(${segmentos.join(", ")})` }}>
          <div><strong>{dinero(total)}</strong><span>Ventas netas</span></div>
        </div>
      )}
    >
      {filas.map((fila) => (
        <tr key={fila.modalidad} className="border-t border-brand-line" data-modalidad-fila={fila.modalidad}>
          <td className="reporte-modalidad"><span className="reporte-muestra" aria-hidden="true" style={{ backgroundColor: colorModalidad(fila.modalidad) }} />{etiquetaModalidad(fila.modalidad)}</td>
          <td className={NUM}>{dinero(fila.monto)}</td>
          <td className={NUM}>{fila.cantidad}</td>
          <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
        </tr>
      ))}
    </TablaSeccion>
  );
}

const ICONOS_METODO = { YAPE: Smartphone, TARJETA: CreditCard, EFECTIVO: Banknote, PAGOEFECTIVO: ReceiptText };

export function TablaMetodos({ filas }) {
  return (
    <TablaSeccion
      icono={CreditCard}
      titulo="Por método de pago"
      descripcion="Ventas por método de pago"
      cabeceras={[["Método"], ["Pedidos", true], ["Monto", true], ["% del total", true]]}
    >
      {filas.map((fila) => {
        const Icono = ICONOS_METODO[fila.metodo] || CreditCard;
        const etiqueta = fila.metodo === "EFECTIVO" ? "Efectivo" : METODOS_PAGO[fila.metodo] || fila.metodo;
        return (
          <tr key={fila.metodo}>
            <td><span className="reporte-metodo"><Icono aria-hidden="true" />{etiqueta}</span></td>
            <td className={NUM}>{fila.cantidad}</td>
            <td className={NUM}>{dinero(fila.monto)}</td>
            <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
          </tr>
        );
      })}
    </TablaSeccion>
  );
}

/** Top 10 de productos. El orden (monto o unidades) lo resuelve el servidor para que el top sea el correcto. */
export function TablaProductos({ filas, orden, onOrden, cargando }) {
  const idSelector = useId();
  return (
    <TablaSeccion
      icono={Trophy}
      titulo="Productos más vendidos"
      descripcion={`productos más vendidos, top 10, ordenados por ${orden === "unidades" ? "unidades" : "monto"}`}
      nota="Top 10 del periodo."
      cabeceras={[["Producto"], ["Unidades", true], ["Subtotal", true], ["% de las ventas", true]]}
      control={(
        <label htmlFor={idSelector} className="reporte-orden">
          Ordenar por
          <select
            id={idSelector}
            value={orden}
            disabled={cargando}
            onChange={(e) => onOrden(e.target.value)}
            className="reporte-orden-control"
          >
            {ORDENES_PRODUCTOS.map((o) => <option key={o.clave} value={o.clave}>{o.etiqueta}</option>)}
          </select>
        </label>
      )}
    >
      {filas.map((fila, indice) => (
        <tr key={fila.producto_id ?? fila.nombre} className="border-t border-brand-line">
          <td><span className="reporte-posicion">{indice + 1}</span>{fila.nombre}</td>
          <td className={NUM}>{fila.unidades}</td>
          <td className={NUM}>{dinero(fila.subtotal)}</td>
          <td className={NUM}>{porcentajeTexto(fila.porcentaje)}</td>
        </tr>
      ))}
    </TablaSeccion>
  );
}

