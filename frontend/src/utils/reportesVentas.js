// Lógica pura del dashboard de Reportes (sin React): rangos rápidos, escala del gráfico, etiquetas, variaciones y porcentajes.
import { formatearHora12 } from "./fechaHora.js";
import { formatearFechaPeruana, hoyLimaISO, sumarDias } from "./movimientos.js";

const dosDigitos = (n) => String(n).padStart(2, "0");

/** «S/ 1,234.50» (Perú). Acepta números o textos con dos decimales. */
export function dinero(valor) {
  return new Intl.NumberFormat("es-PE", {
    style: "currency", currency: "PEN", minimumFractionDigits: 2, maximumFractionDigits: 2,
  }).format(Number(valor || 0));
}

/** Marca del eje vertical: soles enteros cuando el paso lo permite («S/ 1,200»), con decimales si no. */
export function dineroEje(valor, paso = 1) {
  const decimales = paso < 1 ? 2 : 0;
  return new Intl.NumberFormat("es-PE", {
    style: "currency", currency: "PEN", minimumFractionDigits: decimales, maximumFractionDigits: decimales,
  }).format(Number(valor || 0));
}

export const fechaPeru = formatearFechaPeruana;

export const pedidosTexto = (n) => `${n} ${Number(n) === 1 ? "pedido" : "pedidos"}`;

// ------------------------------------------------------------------ rangos rápidos
export const RANGOS_RAPIDOS = [
  { clave: "HOY", etiqueta: "Hoy" },
  { clave: "AYER", etiqueta: "Ayer" },
  { clave: "7D", etiqueta: "Últimos 7 días" },
  { clave: "30D", etiqueta: "Últimos 30 días" },
  { clave: "MES", etiqueta: "Este mes" },
  { clave: "MES_ANTERIOR", etiqueta: "Mes anterior" },
];

/** Rango `{ desde, hasta }` (ISO) de un acceso rápido; «Últimos N días» incluye hoy. */
export function rangoRapido(clave, hoyISO = hoyLimaISO()) {
  switch (clave) {
    case "HOY":
      return { desde: hoyISO, hasta: hoyISO };
    case "AYER": {
      const ayer = sumarDias(hoyISO, -1);
      return { desde: ayer, hasta: ayer };
    }
    case "7D":
      return { desde: sumarDias(hoyISO, -6), hasta: hoyISO };
    case "30D":
      return { desde: sumarDias(hoyISO, -29), hasta: hoyISO };
    case "MES":
      return { desde: `${hoyISO.slice(0, 8)}01`, hasta: hoyISO };
    case "MES_ANTERIOR": {
      const finMesAnterior = sumarDias(`${hoyISO.slice(0, 8)}01`, -1);
      return { desde: `${finMesAnterior.slice(0, 8)}01`, hasta: finMesAnterior };
    }
    default:
      return null;
  }
}

// ------------------------------------------------------------------ gráfico de ventas por día
const PASOS_BASE = [1, 2, 2.5, 5];

/**
 * Escala del eje vertical: entre 3 y 5 marcas (incluido el 0) con un paso «redondo».
 * Devuelve `{ tope, paso, marcas }`; con máximo 0 usa una escala mínima para no dibujar un eje vacío.
 */
export function escalaEjeY(maximo) {
  const max = Number(maximo) > 0 ? Number(maximo) : 0;
  const objetivo = max || 10;
  for (let exponente = -1; exponente < 12; exponente += 1) {
    for (const base of PASOS_BASE) {
      const paso = base * 10 ** exponente;
      const intervalos = Math.max(Math.ceil(objetivo / paso - 1e-9), 2);
      if (intervalos <= 4) {
        const marcas = Array.from({ length: intervalos + 1 }, (_, i) => Number((i * paso).toFixed(4)));
        return { tope: marcas[marcas.length - 1], paso, marcas };
      }
    }
  }
  return { tope: objetivo, paso: objetivo, marcas: [0, objetivo] };
}

/**
 * Índices de las etiquetas del eje X (dd/mm) que caben sin amontonarse: siempre el primero y el último,
 * y el resto cada `k` días según el ancho disponible. `anchoEtiqueta` es el espacio mínimo por etiqueta en px.
 */
export function indicesEtiquetasX(cantidad, anchoUtil, anchoEtiqueta = 56) {
  if (cantidad <= 0) return [];
  if (cantidad === 1) return [0];
  const maxEtiquetas = Math.max(2, Math.floor(anchoUtil / anchoEtiqueta));
  const salto = Math.max(1, Math.ceil((cantidad - 1) / (maxEtiquetas - 1)));
  const indices = [];
  for (let i = 0; i < cantidad - 1; i += salto) indices.push(i);
  // El último día siempre se rotula; si choca con la marca anterior, se retira esa.
  if (indices.length && cantidad - 1 - indices[indices.length - 1] < salto * 0.6) indices.pop();
  indices.push(cantidad - 1);
  return indices;
}

export const etiquetaDiaMes = (iso) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;

/** Texto del tooltip del gráfico: fecha dd/mm/aaaa, monto y cantidad de pedidos. */
export function textoTooltip(fila) {
  return { fecha: fechaPeru(fila.fecha), monto: dinero(fila.monto), pedidos: pedidosTexto(fila.cantidad) };
}

/**
 * Geometría del gráfico para un ancho real en píxeles (el SVG se dibuja a ese ancho: no se escala ni se desplaza).
 * Devuelve barras, marcas del eje Y con su posición y etiquetas del eje X.
 */
export function geometriaGrafico(filas, ancho, alto = 260) {
  const margen = { arriba: 12, derecha: 12, abajo: 34, izquierda: 64 };
  const anchoUtil = Math.max(ancho - margen.izquierda - margen.derecha, 40);
  const altoUtil = alto - margen.arriba - margen.abajo;
  const maximo = Math.max(...filas.map((f) => Number(f.monto)), 0);
  const escala = escalaEjeY(maximo);
  const ranura = filas.length ? anchoUtil / filas.length : anchoUtil;
  const anchoBarra = Math.max(Math.min(ranura * 0.72, 40), 2);
  const yDe = (valor) => margen.arriba + altoUtil - (Number(valor) / escala.tope) * altoUtil;
  return {
    ancho, alto, margen, anchoUtil, altoUtil, escala, ranura, anchoBarra,
    base: margen.arriba + altoUtil,
    barras: filas.map((fila, indice) => {
      const y = yDe(fila.monto);
      return {
        indice, fila, x: margen.izquierda + indice * ranura + (ranura - anchoBarra) / 2, y,
        alto: margen.arriba + altoUtil - y, centro: margen.izquierda + indice * ranura + ranura / 2,
      };
    }),
    marcasY: escala.marcas.map((valor) => ({ valor, y: yDe(valor), etiqueta: dineroEje(valor, escala.paso) })),
    etiquetasX: indicesEtiquetasX(filas.length, anchoUtil).map((indice) => ({
      indice, x: margen.izquierda + indice * ranura + ranura / 2, texto: etiquetaDiaMes(filas[indice].fecha),
    })),
  };
}

/** Resumen para lectores de pantalla: periodo, total y día de mayor venta. */
export function descripcionGrafico(filas) {
  if (!filas.length) return "Sin datos en el periodo.";
  const total = filas.reduce((suma, f) => suma + Number(f.monto), 0);
  const mejor = filas.reduce((a, b) => (Number(b.monto) > Number(a.monto) ? b : a), filas[0]);
  const conVentas = filas.filter((f) => Number(f.monto) > 0).length;
  return `Del ${fechaPeru(filas[0].fecha)} al ${fechaPeru(filas[filas.length - 1].fecha)}: ${dinero(total)} en total, ${conVentas} de ${filas.length} días con ventas. Mayor venta: ${dinero(mejor.monto)} el ${fechaPeru(mejor.fecha)}.`;
}

// ------------------------------------------------------------------ comparación con el periodo anterior
/**
 * Presentación de la variación de una tarjeta. `masEsMejor` indica si subir es bueno (ventas) o malo (reembolsos, cancelados).
 * El significado no depende solo del color: lleva flecha y texto.
 */
export function variacionVisual(item, masEsMejor = true) {
  if (!item || item.variacion_pct === null || item.variacion_pct === undefined) {
    return { texto: "Sin datos previos", flecha: "", tono: "neutro", lectura: "Sin datos previos para comparar" };
  }
  const pct = Math.abs(item.variacion_pct).toLocaleString("es-PE", { maximumFractionDigits: 1 });
  if (item.direccion === "igual") {
    return { texto: "= 0 % vs periodo anterior", flecha: "=", tono: "neutro", lectura: "Sin variación frente al periodo anterior" };
  }
  const sube = item.direccion === "sube";
  const bueno = sube === masEsMejor;
  return {
    texto: `${sube ? "▲" : "▼"} ${pct} % vs periodo anterior`,
    flecha: sube ? "▲" : "▼",
    tono: bueno ? "bueno" : "malo",
    lectura: `${sube ? "Subió" : "Bajó"} ${pct} por ciento frente al periodo anterior`,
  };
}

export const CLASE_TONO = {
  bueno: "text-brand-success",
  malo: "text-brand-error",
  neutro: "text-brand-muted",
};

// ------------------------------------------------------------------ distribuciones
const MODALIDADES = { DELIVERY: "Delivery", RECOJO: "Recojo", EN_MESA: "En mesa", OTRO: "Otra" };
export const etiquetaModalidad = (clave) => MODALIDADES[clave] || clave;

/** «7:00 p. m.» para una hora entera 0-23 (único helper de horas del frontend). */
export const etiquetaHora = (hora) => formatearHora12(`${dosDigitos(hora)}:00`);

export const porcentajeTexto = (valor) => `${Number(valor || 0).toLocaleString("es-PE", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %`;

/** Ancho de barra (0-100) relativo al mayor valor de la serie, para barras comparativas. */
export function anchoRelativo(valor, maximo) {
  const m = Number(maximo) || 0;
  return m > 0 ? Math.max(Math.min((Number(valor) / m) * 100, 100), Number(valor) > 0 ? 2 : 0) : 0;
}

/** Horas pico: las de mayor venta (con ventas), de mayor a menor, hasta `n`. */
export function horasPico(filas, n = 3) {
  return [...filas]
    .filter((f) => Number(f.monto) > 0)
    .sort((a, b) => Number(b.monto) - Number(a.monto) || a.hora - b.hora)
    .slice(0, n)
    .map((f) => f.hora);
}

/** Tramo horario visible del reporte: quita los extremos sin ventas, pero deja al menos 6 horas. */
export function tramoHoras(filas) {
  const activas = filas.filter((f) => Number(f.monto) > 0 || f.cantidad > 0).map((f) => f.hora);
  if (!activas.length) return filas.filter((f) => f.hora >= 10 && f.hora <= 22);
  let desde = Math.min(...activas);
  let hasta = Math.max(...activas);
  while (hasta - desde < 5) {
    if (desde > 0) desde -= 1;
    if (hasta - desde < 5 && hasta < 23) hasta += 1;
  }
  return filas.filter((f) => f.hora >= desde && f.hora <= hasta);
}

export const ORDENES_PRODUCTOS = [
  { clave: "monto", etiqueta: "Monto vendido" },
  { clave: "unidades", etiqueta: "Unidades vendidas" },
];
