// Lógica pura de «Movimientos recientes» y del kardex (sin React): periodos, fechas peruanas, agrupación por día y enlaces.
import { componentesLima } from "./fechaHora.js";

export const PERIODOS = [
  { clave: "HOY", etiqueta: "Hoy" },
  { clave: "7D", etiqueta: "Últimos 7 días" },
  { clave: "30D", etiqueta: "Últimos 30 días" },
  { clave: "MES", etiqueta: "Este mes" },
  { clave: "PERSONALIZADO", etiqueta: "Personalizado" },
];

export const MAX_DIAS_EXPORTACION = 366;

const dos = (n) => String(n).padStart(2, "0");
const aISO = (a, m, d) => `${a}-${dos(m)}-${dos(d)}`;
const MS_DIA = 86400000;
const fechaUTC = (iso) => {
  const [a, m, d] = iso.split("-").map(Number);
  return Date.UTC(a, m - 1, d);
};

/** Fecha de hoy en Lima, «YYYY-MM-DD». */
export function hoyLimaISO(ahora = new Date()) {
  const c = componentesLima(ahora);
  return aISO(c.anio, c.mes, c.dia);
}

export function sumarDias(iso, n) {
  const f = new Date(fechaUTC(iso) + n * MS_DIA);
  return aISO(f.getUTCFullYear(), f.getUTCMonth() + 1, f.getUTCDate());
}

/** Días del periodo contando ambos extremos. */
export const diasEntre = (desde, hasta) => Math.round((fechaUTC(hasta) - fechaUTC(desde)) / MS_DIA) + 1;

/** «dd/mm/aaaa» -> «YYYY-MM-DD» (null si no es una fecha real). */
export function parsearFechaPeruana(texto) {
  const m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(String(texto ?? "").trim());
  if (!m) return null;
  const [d, mes, a] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const f = new Date(Date.UTC(a, mes - 1, d));
  if (f.getUTCFullYear() !== a || f.getUTCMonth() !== mes - 1 || f.getUTCDate() !== d) return null;
  return aISO(a, mes, d);
}

/** «YYYY-MM-DD» -> «dd/mm/aaaa». */
export const formatearFechaPeruana = (iso) => (iso ? iso.split("-").reverse().join("/") : "");

/** Errores del rango personalizado: `{ desde?, hasta? }`, vacío si es válido. */
export function validarRangoPersonalizado({ desde, hasta }, hoyISO) {
  const errores = {};
  const d = parsearFechaPeruana(desde);
  const h = parsearFechaPeruana(hasta);
  if (!d) errores.desde = "Escribe la fecha como dd/mm/aaaa.";
  if (!h) errores.hasta = "Escribe la fecha como dd/mm/aaaa.";
  if (d && h && d > h) errores.hasta = "«Hasta» no puede ser anterior a «Desde».";
  else if (d && h && diasEntre(d, h) > MAX_DIAS_EXPORTACION) errores.hasta = `El periodo no puede superar ${MAX_DIAS_EXPORTACION} días.`;
  if (hoyISO && h && h > hoyISO && !errores.hasta) errores.hasta = "La fecha no puede ser futura.";
  return errores;
}

/**
 * Rango `{ desde, hasta }` (ISO) de un periodo, o `null` si el personalizado aún no es válido.
 * «Últimos 7 días» incluye hoy (hoy y los 6 anteriores).
 */
export function rangoDePeriodo(clave, hoyISO, personalizado = { desde: "", hasta: "" }) {
  switch (clave) {
    case "HOY":
      return { desde: hoyISO, hasta: hoyISO };
    case "7D":
      return { desde: sumarDias(hoyISO, -6), hasta: hoyISO };
    case "30D":
      return { desde: sumarDias(hoyISO, -29), hasta: hoyISO };
    case "MES":
      return { desde: `${hoyISO.slice(0, 8)}01`, hasta: hoyISO };
    case "PERSONALIZADO": {
      if (Object.keys(validarRangoPersonalizado(personalizado, hoyISO)).length) return null;
      return { desde: parsearFechaPeruana(personalizado.desde), hasta: parsearFechaPeruana(personalizado.hasta) };
    }
    default:
      return null;
  }
}

/** Parámetros de la API (listado y resumen) a partir de los filtros de la pantalla. */
export function parametrosMovimientos(filtros, hoyISO) {
  const rango = rangoDePeriodo(filtros.periodo, hoyISO, { desde: filtros.desde, hasta: filtros.hasta });
  const params = {};
  if (rango) {
    params.fecha_desde = rango.desde;
    params.fecha_hasta = rango.hasta;
  }
  if (filtros.tipo) params.tipo = filtros.tipo;
  if (filtros.insumo_id) params.insumo_id = filtros.insumo_id;
  if (String(filtros.codigo ?? "").trim()) params.codigo = String(filtros.codigo).trim();
  return params;
}

/** Parámetros del Excel: el periodo es obligatorio; devuelve `null` si el rango no es válido. */
export function parametrosKardex(filtros, hoyISO, incluirDesactivados = false) {
  const rango = rangoDePeriodo(filtros.periodo, hoyISO, { desde: filtros.desde, hasta: filtros.hasta });
  if (!rango) return null;
  const params = { desde: rango.desde, hasta: rango.hasta };
  if (filtros.tipo) params.tipo = filtros.tipo;
  if (filtros.insumo_id) params.insumo_id = filtros.insumo_id;
  if (incluirDesactivados) params.incluir_desactivados = true;
  return params;
}

/** «Hoy», «Ayer» o «15/11/2026». */
export function etiquetaDia(iso, hoyISO) {
  if (iso === hoyISO) return "Hoy";
  if (iso === sumarDias(hoyISO, -1)) return "Ayer";
  return formatearFechaPeruana(iso);
}

/** Agrupa movimientos (ya ordenados) por día de Lima: `[{ dia, etiqueta, items }]`. */
export function agruparPorDia(items, hoyISO) {
  const grupos = [];
  items.forEach((m) => {
    const c = componentesLima(m.created_at);
    const dia = c ? aISO(c.anio, c.mes, c.dia) : "";
    const ultimo = grupos[grupos.length - 1];
    if (ultimo && ultimo.dia === dia) ultimo.items.push(m);
    else grupos.push({ dia, etiqueta: dia ? etiquetaDia(dia, hoyISO) : "Sin fecha", items: [m] });
  });
  return grupos;
}

/** Ruta al detalle del pedido en el panel de pedidos de la sede. */
export const rutaPedido = (pedidoId) => `/admin/sede/pedidos?pedido=${pedidoId}`;

/**
 * Motivo en partes para pintar el código de pedido como enlace: `[{ texto }]` y `[{ codigo, pedidoId }]`.
 * Si el motivo no menciona el código pero el movimiento es de un pedido, el código se agrega al final.
 */
export function partesMotivo(m) {
  const motivo = m.motivo || "";
  if (!m.pedido_id || !m.pedido_codigo) return [{ texto: motivo || "—" }];
  const i = motivo.indexOf(m.pedido_codigo);
  const enlace = { codigo: m.pedido_codigo, pedidoId: m.pedido_id };
  if (i < 0) return motivo ? [{ texto: motivo + " · " }, enlace] : [enlace];
  return [{ texto: motivo.slice(0, i) }, enlace, { texto: motivo.slice(i + m.pedido_codigo.length) }].filter((p) => p.codigo || p.texto);
}

/** Tarjetas del resumen: las de valor solo aparecen si hay costos. */
export function tarjetasResumen(r) {
  if (!r) return [];
  const t = [
    { clave: "entradas", etiqueta: "Entradas", valor: r.entradas },
    { clave: "salidas_venta", etiqueta: "Salidas por venta", valor: r.salidas_venta },
    { clave: "ajustes", etiqueta: "Ajustes", valor: r.ajustes },
    { clave: "reversiones", etiqueta: "Reversiones", valor: r.reversiones },
  ];
  if (r.valor_consumido !== null && r.valor_consumido !== undefined) t.push({ clave: "valor_consumido", etiqueta: "Valor consumido (S/)", valor: r.valor_consumido, soles: true });
  return t;
}
