/** Etiquetas en español del salón (mesas, cuentas y pedidos en mesa). */
export const ESTADO_MESA = {
  LIBRE: { etiqueta: "Libre", variante: "success" },
  RESERVADA: { etiqueta: "Reservada", variante: "warning" },
  OCUPADA: { etiqueta: "Ocupada", variante: "danger" },
};

export const ESTADO_PEDIDO_MESA = {
  RECIBIDO: { etiqueta: "Recibido", variante: "info" },
  EN_PREPARACION: { etiqueta: "En preparación", variante: "warning" },
  LISTO: { etiqueta: "Listo para llevar", variante: "success" },
  ENTREGADO: { etiqueta: "Entregado", variante: "default" },
  CANCELADO: { etiqueta: "Cancelado", variante: "danger" },
};

/** Un pedido Recibido que aún no salió a cocina se muestra como "Sin enviar". */
export function etiquetaPedido(pedido) {
  if (pedido.estado === "RECIBIDO" && !pedido.enviado_cocina_at) {
    return { etiqueta: "Sin enviar", variante: "default" };
  }
  return ESTADO_PEDIDO_MESA[pedido.estado] || { etiqueta: pedido.estado, variante: "default" };
}
