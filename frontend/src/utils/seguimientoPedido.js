export function normalizarPedidoSeguimiento(pedido, codigoRuta) {
  return {
    ...pedido,
    codigo: pedido.codigo || pedido.codigo_seguimiento || codigoRuta,
    estado: String(pedido.estado ?? "").toUpperCase(),
    estado_pago: String(pedido.estado_pago ?? "").toUpperCase(),
    modalidad: String(pedido.modalidad ?? "").toUpperCase(),
    items: (pedido.items ?? []).map((item) => {
      const platillo = typeof item.platillo === "string" ? item.platillo : item.platillo?.nombre;
      return {
        ...item,
        nombre_producto: item.nombre_producto || item.platillo_nombre || platillo || "Producto",
        subtotal: item.subtotal ?? (item.precio_unitario != null ? Number(item.precio_unitario) * Number(item.cantidad) : null),
      };
    }),
  };
}

export const estadoPedidoFinal = (estado) => estado === "ENTREGADO" || estado === "CANCELADO";


export function accionPagoPedido(pedido) {
  if (!pedido || !["RECOJO", "DELIVERY"].includes(pedido.modalidad)
      || pedido.estado !== "RECIBIDO" || pedido.estado_pago !== "PENDIENTE") return null;
  const intento = pedido.ultimo_pago;
  if (!intento) return "PAGAR";
  if (intento.estado === "FALLIDO") return "REINTENTAR";
  if (intento.estado !== "PENDIENTE") return null;
  return intento.metodo === "PAGOEFECTIVO" ? "INSTRUCCIONES" : "CONSULTAR";
}
