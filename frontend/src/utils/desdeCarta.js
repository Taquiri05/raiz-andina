import { costoParaApi, errorCosto } from "./costos.js";

// Lógica pura de «Agregar desde la carta» (sin React) para poder probarla con `npm run test:unit`.
// El servidor propone, por producto, la unidad (UNIDAD o L), el nombre del insumo y la cantidad de receta
// (`unidad_sugerida` y `opciones`); aquí solo se combinan con lo que el administrador edita.

export const ESTADO_CARTA = {
  SIN_CONTROL: "Sin control de stock",
  CON_RECETA: "Ya tiene receta",
  INSUMO_EXISTENTE: "Ya existe un insumo con ese nombre",
};

export const UNIDADES_CARTA = [
  { valor: "UNIDAD", etiqueta: "Unidad" },
  { valor: "L", etiqueta: "Litros" },
];

const esNumero = (t) => String(t ?? "").trim() !== "" && Number.isFinite(Number(t));
const vacio = (t) => String(t ?? "").trim() === "";

/** Un producto con receta no se toca; el resto se puede marcar. */
export const seleccionable = (producto) => producto.estado !== "CON_RECETA";

/** Ids marcados por defecto: todos los seleccionables. */
export const seleccionInicial = (productos) => productos.filter(seleccionable).map((p) => p.id);

/** Opción del producto para una unidad: `{ nombre_insumo, cantidad_receta, insumo }`. */
export const opcionDe = (producto, unidad) => producto.opciones?.[unidad] ?? { nombre_insumo: producto.nombre, cantidad_receta: 1, insumo: producto.insumo ?? null };

/** Estado según la unidad elegida: si ya hay un insumo con ese nombre y esa unidad, se vinculará en vez de crearse. */
export function estadoEfectivo(producto, unidad) {
  if (producto.estado === "CON_RECETA") return "CON_RECETA";
  return opcionDe(producto, unidad).insumo ? "INSUMO_EXISTENTE" : "SIN_CONTROL";
}

/** Valores iniciales de un producto: unidad propuesta y la cantidad de receta sugerida para esa unidad. */
export function valorInicial(producto) {
  const unidad = producto.unidad_sugerida ?? "UNIDAD";
  return { unidad, cantidad: String(opcionDe(producto, unidad).cantidad_receta) };
}

/** Cambia la unidad de un producto y vuelve a proponer su cantidad de receta. */
export function cambiarUnidad(valores, producto, unidad) {
  return { ...valores, [producto.id]: { unidad, cantidad: String(opcionDe(producto, unidad).cantidad_receta) } };
}

/** Clave del insumo que usará un producto: productos con el mismo nombre de insumo y unidad comparten stock. */
export const claveGrupo = (producto, unidad) => `${unidad}|${opcionDe(producto, unidad).nombre_insumo.trim().toLowerCase()}`;

/**
 * Insumos que resultan de los productos marcados. Cada grupo es un insumo (nuevo o existente) que puede alimentar
 * a varios productos, p. ej. «Chicha morada (vaso)» y «Chicha morada (jarra)» → un solo insumo «Chicha morada» en litros.
 */
export function gruposSeleccionados(productos, ids, valores) {
  const grupos = new Map();
  productos
    .filter((p) => ids.includes(p.id) && seleccionable(p))
    .forEach((p) => {
      const unidad = valores[p.id]?.unidad ?? valorInicial(p).unidad;
      const clave = claveGrupo(p, unidad);
      const opcion = opcionDe(p, unidad);
      if (!grupos.has(clave)) grupos.set(clave, { clave, nombre: opcion.nombre_insumo, unidad, existente: opcion.insumo, productos: [] });
      grupos.get(clave).productos.push(p);
    });
  return [...grupos.values()];
}

/** Stock y mínimo de un grupo: lo escrito o, si es un insumo existente, 0 a sumar y su mínimo actual. */
export const stockDeGrupo = (grupo, stocks) =>
  stocks[grupo.clave] ?? (grupo.existente ? { stock: "0", minimo: String(grupo.existente.stock_minimo ?? 0) } : { stock: "", minimo: "" });

/** Copia stock (y mínimo, salvo en insumos existentes) a todos los grupos; ignora los campos vacíos. */
export function aplicarATodos(stocks, grupos, { stock, minimo }) {
  const siguiente = { ...stocks };
  grupos.forEach((g) => {
    const actual = stockDeGrupo(g, stocks);
    siguiente[g.clave] = {
      stock: !vacio(stock) ? String(stock) : actual.stock,
      minimo: !vacio(minimo) && !g.existente ? String(minimo) : actual.minimo,
      ...(actual.costo !== undefined ? { costo: actual.costo } : {}),
    };
  });
  return siguiente;
}

/**
 * Errores de lo marcado: `{ ["g:" + clave]: { stock?, minimo? }, ["p:" + id]: { cantidad? } }`; vacío si todo es válido.
 * El stock y el mínimo se piden por insumo; la cantidad de receta, por producto.
 */
export function validarSeleccion(grupos, stocks, valores) {
  const errores = {};
  grupos.forEach((g) => {
    const v = stockDeGrupo(g, stocks);
    const e = {};
    if (!esNumero(v.stock)) e.stock = "Indica el stock inicial (puede ser 0).";
    else if (Number(v.stock) < 0) e.stock = "No puede ser negativo.";
    if (!esNumero(v.minimo)) e.minimo = "Indica el mínimo (puede ser 0).";
    else if (Number(v.minimo) < 0) e.minimo = "No puede ser negativo.";
    if (errorCosto(v.costo)) e.costo = errorCosto(v.costo);
    if (e.stock || e.minimo || e.costo) errores[`g:${g.clave}`] = e;
    g.productos.forEach((p) => {
      const cantidad = valores[p.id]?.cantidad;
      if (!esNumero(cantidad) || Number(cantidad) <= 0) errores[`p:${p.id}`] = { cantidad: "Indica una cantidad mayor que 0." };
    });
  });
  return errores;
}

/** Resumen previo: insumos que se crean, insumos existentes que se vinculan y recetas que resultan. */
export function resumenCreacion(grupos) {
  const vincular = grupos.filter((g) => g.existente).length;
  return { crear: grupos.length - vincular, vincular, recetas: grupos.reduce((n, g) => n + g.productos.length, 0) };
}

/** Cuerpo del POST: un ítem por producto marcado, con su unidad, su cantidad de receta y el stock de su insumo. */
export function armarCuerpo(productos, ids, valores, stocks) {
  const grupos = gruposSeleccionados(productos, ids, valores);
  const items = [];
  grupos.forEach((g) => {
    const { stock, minimo, costo } = stockDeGrupo(g, stocks);
    g.productos.forEach((p) =>
      items.push({
        producto_id: p.id,
        unidad: g.unidad,
        cantidad_receta: String(valores[p.id].cantidad).trim(),
        stock_actual: String(stock).trim(),
        stock_minimo: String(minimo).trim(),
        ...(costoParaApi(costo) ? { costo_unitario: costoParaApi(costo) } : {}),
      })
    );
  });
  return { items };
}

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

/** Mensaje del resultado: «Se crearon 5 insumos y 5 recetas». */
export function mensajeResultado(r) {
  const partes = [];
  if (r.insumos_creados) partes.push(`${r.insumos_creados === 1 ? "se creó" : "se crearon"} ${plural(r.insumos_creados, "insumo", "insumos")}`);
  if (r.insumos_reutilizados) partes.push(`${r.insumos_reutilizados === 1 ? "se vinculó" : "se vincularon"} ${plural(r.insumos_reutilizados, "insumo existente", "insumos existentes")}`);
  const base = partes.length ? partes.join(", ") : "no hubo cambios";
  const texto = `${base.charAt(0).toUpperCase()}${base.slice(1)} y ${plural(r.recetas_creadas, "receta", "recetas")}.`;
  const n = r.omitidos?.length || 0;
  if (!n) return texto;
  return `${texto} ${n === 1 ? "Se omitió 1 producto que ya tenía receta." : `Se omitieron ${n} productos que ya tenían receta.`}`;
}
