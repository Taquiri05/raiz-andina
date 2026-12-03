import { accionPagoPedido, estadoPedidoFinal, normalizarPedidoSeguimiento } from "@/utils/seguimientoPedido";

test("Takeaway usa el código, los estados y los nombres que devuelve la API actual", () => {
  const pedido = normalizarPedidoSeguimiento({ codigo: "RAIZ-ABC123", estado: "EN_PREPARACION", estado_pago: "PENDIENTE", modalidad: "RECOJO", items: [
    { id: 1, nombre_producto: "Puca picante", cantidad: 1, subtotal: 0, precio_unitario: 18 },
  ] }, "RAIZ-OTRO00");
  expect(pedido.codigo).toBe("RAIZ-ABC123");
  expect(pedido.estado).toBe("EN_PREPARACION");
  expect(pedido.estado_pago).toBe("PENDIENTE");
  expect(pedido.items[0].nombre_producto).toBe("Puca picante");
  expect(pedido.items[0].subtotal).toBe(0);
});

test("un enlace antiguo de seguimiento conserva sus nombres y calcula el subtotal si falta", () => {
  const pedido = normalizarPedidoSeguimiento({ codigo_seguimiento: "RAIZ-ABC123", estado: "entregado", items: [
    { platillo: "Caldo de mote", cantidad: 2, precio_unitario: "15.00" },
    { platillo_nombre: "Chicha morada", cantidad: 1 },
  ] });
  expect(pedido.codigo).toBe("RAIZ-ABC123");
  expect(estadoPedidoFinal(pedido.estado)).toBe(true);
  expect(pedido.items[0]).toMatchObject({ nombre_producto: "Caldo de mote", subtotal: 30 });
  expect(pedido.items[1]).toMatchObject({ nombre_producto: "Chicha morada", subtotal: null });
  expect(normalizarPedidoSeguimiento({ estado: "recibido" }, "RAIZ-RUTA00")).toMatchObject({ codigo: "RAIZ-RUTA00", estado: "RECIBIDO", items: [] });
});

test("solo ofrece crear otro intento si no existe uno activo", () => {
  const pedido = { modalidad: "RECOJO", estado: "RECIBIDO", estado_pago: "PENDIENTE" };
  expect(accionPagoPedido(pedido)).toBe("PAGAR");
  expect(accionPagoPedido({ ...pedido, ultimo_pago: { estado: "FALLIDO" } })).toBe("REINTENTAR");
  expect(accionPagoPedido({ ...pedido, modalidad: "DELIVERY",
    ultimo_pago: { estado: "PENDIENTE", metodo: "PAGOEFECTIVO" } })).toBe("INSTRUCCIONES");
  expect(accionPagoPedido({ ...pedido, ultimo_pago: { estado: "PENDIENTE", metodo: "YAPE" } })).toBe("CONSULTAR");
  expect(accionPagoPedido({ ...pedido, modalidad: "EN_MESA" })).toBeNull();
  expect(accionPagoPedido({ ...pedido, estado: "CANCELADO" })).toBeNull();
  expect(accionPagoPedido({ ...pedido, estado_pago: "CONFIRMADO" })).toBeNull();
});
