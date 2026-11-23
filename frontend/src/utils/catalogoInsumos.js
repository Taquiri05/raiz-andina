// Lógica pura del catálogo de insumos (sin React) para poder probarla con `npm run test:unit`.

import { costoParaApi, errorCosto } from "./costos.js";

export const SIN_CATEGORIA = "Sin categoría";
export const FILTRO_SIN_CATEGORIA = "__SIN_CATEGORIA__";

/** Clave de comparación: sin tildes, en minúsculas y con espacios simples ("Pollo" == " pollo "). Igual que el backend. */
export function normalizarNombre(nombre) {
  return String(nombre ?? "")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean)
    .join(" ");
}

/** Conjunto de nombres normalizados de los insumos ya registrados en la sede. */
export const nombresRegistrados = (insumos) => new Set((insumos || []).map((i) => normalizarNombre(i.nombre)));

export const claveItem = (categoria, nombre) => `${categoria}|${nombre}`;

/** Categorías del catálogo cuyos insumos coinciden con el texto (sin tildes ni mayúsculas); sin texto, todas. */
export function filtrarCatalogo(categorias, texto) {
  const clave = normalizarNombre(texto);
  if (!clave) return categorias;
  return categorias
    .map((c) => ({ ...c, items: c.items.filter((i) => normalizarNombre(i.nombre).includes(clave)) }))
    .filter((c) => c.items.length > 0);
}

const esNumero = (t) => String(t ?? "").trim() !== "" && Number.isFinite(Number(t));

/** Copia stock y mínimo a las filas indicadas (atajo «Aplicar a todos» por categoría); un campo vacío no pisa lo escrito. */
export function aplicarATodosCategoria(valores, claves, { stock, minimo }) {
  const siguiente = { ...valores };
  claves.forEach((k) => {
    const actual = siguiente[k] || {};
    siguiente[k] = {
      ...actual,
      stock: String(stock ?? "").trim() !== "" ? String(stock) : actual.stock ?? "",
      minimo: String(minimo ?? "").trim() !== "" ? String(minimo) : actual.minimo ?? "",
    };
  });
  return siguiente;
}

/**
 * Valida las filas a crear (`{ clave, nombre, stock, minimo }`). Devuelve `{ [clave]: { nombre?, stock?, minimo? } }`:
 * nombre ya registrado o repetido (comparando sin tildes ni mayúsculas), y stock/mínimo vacíos o negativos.
 */
export function validarLote(filas, insumos) {
  const registrados = nombresRegistrados(insumos);
  const vistos = new Map();
  const errores = {};
  filas.forEach((f) => {
    const e = {};
    const nombre = String(f.nombre ?? "").trim();
    const clave = normalizarNombre(nombre);
    if (nombre.length < 2) e.nombre = "Escribe el nombre del insumo (mínimo 2 letras).";
    else if (nombre.length > 80) e.nombre = "El nombre admite hasta 80 caracteres.";
    else if (registrados.has(clave)) e.nombre = "Ya registrado en esta sede.";
    else if (vistos.has(clave)) e.nombre = "Está repetido en la lista.";
    if (clave) vistos.set(clave, true);
    if (!esNumero(f.stock)) e.stock = "Indica el stock inicial (puede ser 0).";
    else if (Number(f.stock) < 0) e.stock = "No puede ser negativo.";
    if (!esNumero(f.minimo)) e.minimo = "Indica el mínimo (puede ser 0).";
    else if (Number(f.minimo) < 0) e.minimo = "No puede ser negativo.";
    if (errorCosto(f.costo)) e.costo = errorCosto(f.costo);
    if (Object.keys(e).length) errores[f.clave] = e;
  });
  return errores;
}

/** Cuerpo del POST /inventario/insumos/lote. */
export function armarCuerpoLote(filas, sedeId) {
  return {
    items: filas.map((f) => ({
      nombre: String(f.nombre).trim().replace(/\s+/g, " "),
      unidad: f.unidad,
      ...(f.categoria ? { categoria: f.categoria } : {}),
      stock_actual: String(f.stock).trim(),
      stock_minimo: String(f.minimo).trim(),
      ...(costoParaApi(f.costo) ? { costo_unitario: costoParaApi(f.costo) } : {}),
    })),
    ...(sedeId ? { sede_id: sedeId } : {}),
  };
}

export const mensajeResultadoLote = (n) => `${n === 1 ? "Se creó 1 insumo" : `Se crearon ${n} insumos`}.`;

/** Agrupa insumos por categoría (orden alfabético; «Sin categoría» al final). */
export function agruparPorCategoria(insumos) {
  const grupos = new Map();
  insumos.forEach((i) => {
    const nombre = i.categoria || SIN_CATEGORIA;
    if (!grupos.has(nombre)) grupos.set(nombre, []);
    grupos.get(nombre).push(i);
  });
  return [...grupos.entries()]
    .sort(([a], [b]) => (a === SIN_CATEGORIA ? 1 : b === SIN_CATEGORIA ? -1 : a.localeCompare(b, "es")))
    .map(([categoria, lista]) => ({ categoria, insumos: lista }));
}

/** Filtro de la lista: "" todas, FILTRO_SIN_CATEGORIA los sin categoría, o el nombre de la categoría. */
export function filtrarPorCategoria(insumos, categoria = "") {
  if (!categoria) return insumos;
  if (categoria === FILTRO_SIN_CATEGORIA) return insumos.filter((i) => !i.categoria);
  return insumos.filter((i) => i.categoria === categoria);
}

/** Categorías de la carta que se proponen por defecto en «Agregar desde la carta»: bebidas y similares. */
export function pareceCategoriaBebida(nombre) {
  return /\b(bebidas?|gaseosas?|refrescos?|jugos?|chichas?|cervezas?|aguas?|infusion(es)?|cafes?|tragos?)\b/.test(normalizarNombre(nombre));
}

/**
 * «Agregar desde la carta» es para productos que se venden tal cual (bebidas). Avisa cuando la categoría elegida
 * no lo parece, sin impedir el uso.
 */
export function pareceCategoriaPreparada(nombre) {
  return !/beb|gaseos|agua|cerveza|licor|jugo|refresc|vino|gaseosa|snack|golosin/.test(normalizarNombre(nombre));
}
