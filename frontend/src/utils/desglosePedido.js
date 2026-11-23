/**
 * Desglose de importes del seguimiento de pedido. Con cupón (descuento > 0) muestra Subtotal, Descuento
 * (con el código del cupón) y Total, igual que el comprobante; sin cupón devuelve null y la pantalla
 * conserva solo la línea de Total.
 */
export function desglosePedido(pedido) {
  const descuento = Number(pedido?.descuento) || 0;
  if (descuento <= 0) return null;
  const delivery = Number(pedido.costo_delivery) || 0;
  const filas = [
    { clave: "subtotal", etiqueta: "Subtotal", monto: Number(pedido.subtotal) || 0, negativo: false },
    {
      clave: "descuento",
      etiqueta: pedido.cupon_codigo ? `Descuento (cupón ${pedido.cupon_codigo})` : "Descuento",
      monto: descuento,
      negativo: true,
    },
  ];
  if (delivery > 0) filas.push({ clave: "delivery", etiqueta: "Delivery", monto: delivery, negativo: false });
  return filas;
}
