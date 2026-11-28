import { useCallback, useEffect, useId, useRef, useState } from "react";
import { descripcionGrafico, dinero, fechaPeru, geometriaGrafico, pedidosTexto, textoTooltip } from "@/utils/reportesVentas";

const ANCHO_INICIAL = 640;
const ALTO = 260;

/** Ancho real del contenedor: el SVG se dibuja a ese ancho, así se adapta sin escalar el texto ni desplazarse. */
function useAnchoDe(ref) {
  const [ancho, setAncho] = useState(ANCHO_INICIAL);
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const medir = () => setAncho(Math.max(Math.round(el.getBoundingClientRect().width), 220));
    medir();
    if (typeof ResizeObserver === "undefined") return undefined;
    const observador = new ResizeObserver(medir);
    observador.observe(el);
    return () => observador.disconnect();
  }, [ref]);
  return ancho;
}

/**
 * «Ventas netas por día»: barras con eje vertical en soles, líneas guía suaves y tooltip (cursor o teclado).
 * Los días sin ventas se dibujan en cero. Una tabla equivalente oculta acompaña a lectores de pantalla.
 * `indiceInicial` solo sirve para dejar un tooltip abierto (pruebas).
 */
export function GraficoVentasDia({ filas, indiceInicial = null, alto = ALTO }) {
  const contenedor = useRef(null);
  const ancho = useAnchoDe(contenedor);
  const [activo, setActivo] = useState(indiceInicial);
  const idTooltip = useId();
  const g = geometriaGrafico(filas, ancho, alto);
  const barraActiva = activo !== null ? g.barras[activo] : null;

  const alTeclado = useCallback((evento) => {
    const ultimo = filas.length - 1;
    const siguiente = {
      ArrowRight: (i) => Math.min((i ?? -1) + 1, ultimo),
      ArrowLeft: (i) => Math.max((i ?? 1) - 1, 0),
      Home: () => 0,
      End: () => ultimo,
    }[evento.key];
    if (!siguiente) return;
    evento.preventDefault();
    setActivo(siguiente);
  }, [filas.length]);

  const tooltip = barraActiva ? textoTooltip(barraActiva.fila) : null;
  // El tooltip se ancla a la barra, pero sin salirse del contenedor.
  const izquierdaTooltip = barraActiva ? Math.min(Math.max(barraActiva.centro, 84), ancho - 84) : 0;

  return (
    <div ref={contenedor} className="relative w-full min-w-0 overflow-hidden" data-testid="grafico-ventas-por-dia">
      <div
        role="group"
        tabIndex={0}
        aria-label="Gráfico de ventas netas por día. Usa las flechas izquierda y derecha para recorrer los días."
        aria-describedby={`${idTooltip}-resumen ${idTooltip}-tooltip`}
        onKeyDown={alTeclado}
        onFocus={() => setActivo((i) => (i === null ? filas.length - 1 : i))}
        onBlur={() => setActivo(null)}
        onMouseLeave={() => setActivo(null)}
        className="reporte-grafico-interactivo"
        data-grafico-interactivo
      >
        <svg
          className="block max-w-full"
          width={g.ancho}
          height={g.alto}
          viewBox={`0 0 ${g.ancho} ${g.alto}`}
          role="img"
          aria-label="Gráfico de ventas netas y cantidad de ventas por día"
        >
          <title>Ventas netas y cantidad de ventas por día</title>
          <defs>
            <linearGradient id={`${idTooltip}-barra`} x1="0" y1="0" x2="0" y2="1">
              <stop stopColor="#c2602a" />
              <stop offset="100%" stopColor="#8b3310" />
            </linearGradient>
          </defs>
          {g.marcasY.map((marca) => (
            <g key={marca.valor} data-marca-y>
              <line x1={g.margen.izquierda} x2={g.ancho - g.margen.derecha} y1={marca.y} y2={marca.y} stroke="var(--ra-linea)" strokeWidth="1" opacity={marca.valor === 0 ? 1 : 0.6} strokeDasharray={marca.valor === 0 ? undefined : "3 3"} />
              <text x={g.margen.izquierda - 8} y={marca.y + 4} textAnchor="end" fontSize="13" fill="var(--ra-secundario)">{marca.etiqueta}</text>
            </g>
          ))}
          {g.barras.map((barra) => (
            <g key={barra.fila.fecha} onMouseEnter={() => setActivo(barra.indice)} onClick={() => setActivo(barra.indice)}>
              <rect x={g.margen.izquierda + barra.indice * g.ranura} y={g.margen.arriba} width={g.ranura} height={g.altoUtil} fill="transparent" />
              <rect
                x={barra.x} y={barra.y} width={g.anchoBarra} height={Math.max(barra.alto, 0)} rx="2"
                fill={`url(#${idTooltip}-barra)`} opacity={activo === null || activo === barra.indice ? 1 : 0.55}
                data-barra-dia={barra.fila.fecha}
              />
            </g>
          ))}
          {g.etiquetasX.map((etiqueta) => (
            <text key={etiqueta.indice} x={etiqueta.x} y={g.base + 20} textAnchor="middle" fontSize="13" fill="var(--ra-secundario)">{etiqueta.texto}</text>
          ))}
        </svg>
      </div>

      {tooltip && (
        <div
          id={`${idTooltip}-tooltip`}
          role="status"
          className="pointer-events-none absolute z-10 w-44 -translate-x-1/2 rounded-lg border border-brand-line bg-brand-surface p-3 text-base shadow-card"
          style={{ left: izquierdaTooltip, top: Math.max(barraActiva.y - 78, 0) }}
          data-tooltip-grafico
        >
          <p className="font-semibold text-brand-ink">{tooltip.fecha}</p>
          <p className="tabular-nums text-brand-ink">{tooltip.monto}</p>
          <p className="text-brand-muted">{tooltip.pedidos}</p>
        </div>
      )}
      {!tooltip && <span id={`${idTooltip}-tooltip`} className="sr-only" />}
      <p id={`${idTooltip}-resumen`} className="sr-only">{descripcionGrafico(filas)}</p>

      <table className="sr-only" data-testid="tabla-ventas-por-dia-accesible">
        <caption>Ventas netas por día</caption>
        <thead>
          <tr><th scope="col">Fecha</th><th scope="col">Pedidos</th><th scope="col">Monto</th></tr>
        </thead>
        <tbody>
          {filas.map((fila) => (
            <tr key={fila.fecha}><td>{fechaPeru(fila.fecha)}</td><td>{pedidosTexto(fila.cantidad)}</td><td>{dinero(fila.monto)}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
