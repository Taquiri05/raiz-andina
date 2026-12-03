import api from "./api";

export const pedidoService = {
  /** POST /api/pedidos — Crea un pedido delivery/recojo (RF-PED-01 a 03). */
  crear: (datos, clave) =>
    (clave ? api.post("/pedidos", datos, { headers: { "Idempotency-Key": clave } }) : api.post("/pedidos", datos))
      .then((r) => r.data),

  /** GET /api/pedidos/mis-pedidos - Historial privado paginado del CLIENTE. */
  listarMisPedidos: (pagina = 1, porPagina = 10) =>
    api
      .get("/pedidos/mis-pedidos", { params: { pagina, por_pagina: porPagina } })
      .then((r) => r.data),

  /** GET /api/pedidos/:id/repetir - Líneas para repetir un pedido propio (HU-23). Solo lectura. */
  repetir: (id) => api.get(`/pedidos/${id}/repetir`).then((r) => r.data),

  /** POST /api/pedidos/:id/cancelar-cliente — El cliente (o el invitado con su token) cancela un pedido RECIBIDO (HU-24). */
  cancelarCliente: (id, tokenSeguimiento) =>
    api
      .post(`/pedidos/${id}/cancelar-cliente`, null, {
        headers: tokenSeguimiento ? { "X-Seguimiento-Token": tokenSeguimiento } : {},
      })
      .then((r) => r.data),

  /** PATCH /api/pedidos/:id/estado — Avanza el estado (RF-PED-04, RF-KDS-06). */
  cambiarEstado: (id, estado) => api.patch(`/pedidos/${id}/estado`, { estado }).then((r) => r.data),
};
