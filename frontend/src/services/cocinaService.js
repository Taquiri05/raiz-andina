import api from "./api";

export const cocinaService = {
  /** GET /api/cocina/pedidos — Tablero de cocina, sin precios (RF-KDS-01/02/04). */
  listarPedidos: () => api.get("/cocina/pedidos").then((r) => r.data),

  /** PATCH /api/pedidos/:id/estado — Avanza el pedido a `estado` (RF-KDS-03). */
  avanzarEstado: (pedidoId, estado) =>
    api.patch(`/pedidos/${pedidoId}/estado`, { estado }).then((r) => r.data),
};
