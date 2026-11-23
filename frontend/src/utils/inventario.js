/** Lógica pura de presentación del inventario: unidades, estado de stock, orden y capacidad de una receta. */

export const UNIDADES_INSUMO = [
  { valor: "KG", etiqueta: "Kilogramos (kg)", simbolo: "kg" },
  { valor: "G", etiqueta: "Gramos (g)", simbolo: "g" },
  { valor: "L", etiqueta: "Litros (L)", simbolo: "L" },
  { valor: "ML", etiqueta: "Mililitros (ml)", simbolo: "ml" },
  { valor: "UNIDAD", etiqueta: "Unidades", simbolo: "unidad", plural: "unidades" },
];

/** «KG» -> «kg», «UNIDAD» -> «unidad(es)»: nunca se muestran las siglas en mayúsculas. */
export function simboloUnidad(unidad, cantidad = 2) {
  const u = UNIDADES_INSUMO.find((x) => x.valor === String(unidad || "").toUpperCase());
  if (!u) return String(unidad || "").toLowerCase();
  return u.plural && Number(cantidad) !== 1 ? u.plural : u.simbolo;
}

/** Número con hasta 3 decimales y separador de miles de Perú: 1234.5 -> «1 234,5». */
export function numeroInsumo(valor) {
  return Number(valor || 0).toLocaleString("es-PE", { maximumFractionDigits: 3 });
}

/** «2 kg», «1 unidad», «12 unidades». */
export function cantidadConUnidad(valor, unidad) {
  return numeroInsumo(valor) + " " + simboloUnidad(unidad, valor);
}

/** Estado del stock: agotado (0), bajo (en o por debajo del mínimo) o disponible. */
export function estadoStock(insumo) {
  const stock = Number(insumo?.stock_actual ?? 0);
  if (stock <= 0) return "AGOTADO";
  if (stock <= Number(insumo?.stock_minimo ?? 0)) return "BAJO";
  return "DISPONIBLE";
}

export const ETIQUETA_ESTADO_STOCK = { AGOTADO: "Agotado", BAJO: "Stock bajo", DISPONIBLE: "Disponible" };
const GRAVEDAD = { AGOTADO: 0, BAJO: 1, DISPONIBLE: 2 };

/** Nivel de la barra (0 a 100): el doble del mínimo se considera «lleno»; sin mínimo, cualquier stock es lleno. */
export function porcentajeNivel(insumo) {
  const stock = Number(insumo?.stock_actual ?? 0);
  const minimo = Number(insumo?.stock_minimo ?? 0);
  if (stock <= 0) return 0;
  if (minimo <= 0) return 100;
  return Math.max(4, Math.min(100, Math.round((stock / (minimo * 2)) * 100)));
}

/** Primero los críticos (agotados, luego bajos); dentro de cada grupo, el de menor nivel y después por nombre. */
export function ordenarInsumos(insumos, criterio = "criticos") {
  const porNombre = (a, b) => a.nombre.localeCompare(b.nombre, "es");
  const copia = [...insumos];
  if (criterio === "nombre") return copia.sort(porNombre);
  return copia.sort(
    (a, b) =>
      GRAVEDAD[estadoStock(a)] - GRAVEDAD[estadoStock(b)] || porcentajeNivel(a) - porcentajeNivel(b) || porNombre(a, b)
  );
}

export function contarInsumos(insumos) {
  // Los contadores solo cuentan insumos activos; los desactivados se informan aparte.
  const activos = insumos.filter((i) => i.activo !== false);
  const total = { total: activos.length, bajos: 0, agotados: 0, desactivados: insumos.length - activos.length };
  activos.forEach((i) => {
    const estado = estadoStock(i);
    if (estado === "AGOTADO") total.agotados += 1;
    if (estado === "BAJO") total.bajos += 1;
  });
  return total;
}

/**
 * Filtra por estado: "" (por defecto) muestra solo activos; "TODOS" activos y desactivados; "DESACTIVADOS" solo los
 * desactivados; "DISPONIBLE" | "BAJO" | "AGOTADO" filtran entre los activos.
 */
export function filtrarInsumosPorEstado(insumos, estado = "") {
  if (estado === "TODOS") return insumos;
  if (estado === "DESACTIVADOS") return insumos.filter((i) => i.activo === false);
  const activos = insumos.filter((i) => i.activo !== false);
  return estado ? activos.filter((i) => estadoStock(i) === estado) : activos;
}

/** Productos cuya receta usa el insumo. `recetas`: `[{ producto: {id, nombre}, ingredientes: [{insumo_id}] }]`. */
export function productosQueUsan(insumoId, recetas) {
  return (recetas || [])
    .filter((r) => (r.ingredientes || []).some((f) => Number(f.insumo_id) === Number(insumoId)))
    .map((r) => r.producto);
}

/**
 * Cuántos platos alcanzan con el stock actual según la receta (`[{insumo_id, cantidad}]`, cantidad por plato).
 * Devuelve `{ platos, limitante }`; sin receta, `platos` es null. Si algún insumo no alcanza para un plato, `platos` es 0
 * y `limitante` es el insumo que falta (el plato quedaría agotado).
 */
export function capacidadDeReceta(ingredientes, insumos) {
  if (!ingredientes || ingredientes.length === 0) return { platos: null, limitante: null };
  let platos = Infinity;
  let limitante = null;
  for (const fila of ingredientes) {
    const insumo = insumos.find((i) => i.id === Number(fila.insumo_id));
    const porPlato = Number(fila.cantidad);
    if (!insumo || !(porPlato > 0)) continue;
    const alcanza = Math.floor(Number(insumo.stock_actual) / porPlato);
    if (alcanza < platos) {
      platos = alcanza;
      limitante = insumo;
    }
  }
  return { platos: Number.isFinite(platos) ? platos : null, limitante };
}

export const ETIQUETA_MOVIMIENTO = {
  ENTRADA: { etiqueta: "Entrada", variante: "success" },
  SALIDA_VENTA: { etiqueta: "Salida por venta", variante: "info" },
  AJUSTE: { etiqueta: "Ajuste", variante: "warning" },
  REVERSION: { etiqueta: "Reversión", variante: "default" },
};

/** Cantidad con signo explícito: «+3 kg», «-4 kg». */
export function cantidadConSigno(valor, unidad) {
  const n = Number(valor || 0);
  return (n > 0 ? "+" : n < 0 ? "−" : "") + numeroInsumo(Math.abs(n)) + " " + simboloUnidad(unidad, Math.abs(n));
}
