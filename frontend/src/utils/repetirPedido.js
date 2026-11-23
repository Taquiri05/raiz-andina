/** Lógica pura de "Repetir pedido" (HU-23): qué confirmar y qué avisar. Sin React ni stores. */

export const MOTIVOS_NO_DISPONIBLE = {
  AGOTADO: "Agotado por ahora",
  DESACTIVADO: "Ya no está en la carta",
  NO_EXISTE: "Ya no existe en la carta",
  OTRA_SEDE: "No se vende en esta sede",
};

const MOTIVO_GENERICO = "No está disponible";

export function textoMotivo(motivo) {
  return MOTIVOS_NO_DISPONIBLE[motivo] || MOTIVO_GENERICO;
}

/**
 * Qué confirmación pide cargar el pedido en el carrito.
 * - "ninguna": sin sede elegida o misma sede, y carrito vacío.
 * - "cambiar_sede": sede distinta con carrito vacío.
 * - "reemplazar": misma sede (o sin sede) con productos en el carrito.
 * - "cambiar_y_reemplazar": sede distinta con productos en el carrito (una sola confirmación).
 */
export function tipoConfirmacion({ sedeActualId, sedeDestinoId, cantidadItemsCarrito }) {
  const distinta = sedeActualId != null && sedeActualId !== sedeDestinoId;
  const conProductos = cantidadItemsCarrito > 0;
  if (distinta && conProductos) return "cambiar_y_reemplazar";
  if (distinta) return "cambiar_sede";
  if (conProductos) return "reemplazar";
  return "ninguna";
}

/**
 * Productos cuyo precio cambió. Los precios llegan del backend ya como valores
 * con dos decimales; se comparan tal cual, sin operaciones aritméticas.
 */
export function preciosCambiados(itemsAgregables) {
  return itemsAgregables
    .filter((i) => i.precio_original !== i.precio_actual)
    .map((i) => ({ nombre: i.nombre, antes: i.precio_original, ahora: i.precio_actual }));
}

/** Aviso que se muestra una sola vez en /carrito tras cargar el pedido. */
export function construirAviso(respuesta) {
  return {
    noDisponibles: respuesta.items_no_disponibles.map((i) => ({
      nombre: i.nombre,
      motivo: textoMotivo(i.motivo),
    })),
    preciosCambiados: preciosCambiados(respuesta.items_agregables),
  };
}

export function hayAviso(aviso) {
  return Boolean(aviso && (aviso.noDisponibles.length > 0 || aviso.preciosCambiados.length > 0));
}
