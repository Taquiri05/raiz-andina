import api from "./api";

export const pagoService = {
  /** POST /api/pedidos/:id/pagos — Crea un intento de pago (RF-PAG-01). */
  crear: (pedidoId, datos, tokenSeguimiento) => api.post(`/pedidos/${pedidoId}/pagos`, datos, {
    headers: tokenSeguimiento ? { "X-Seguimiento-Token": tokenSeguimiento } : {},
  }).then((r) => r.data),

  instrucciones: (pedidoId, tokenSeguimiento) => api.get(`/pedidos/${pedidoId}/pagos/instrucciones`, {
    headers: tokenSeguimiento ? { "X-Seguimiento-Token": tokenSeguimiento } : {},
  }).then((r) => r.data),

  /** GET /api/pedidos/estado/:codigo — Seguimiento en tiempo real (RF-PED-05). */
  obtenerPorCodigo: (codigo, tokenSeguimiento) =>
    api
      .get(`/pedidos/estado/${codigo}`, {
        headers: tokenSeguimiento ? { "X-Seguimiento-Token": tokenSeguimiento } : {},
      })
      .then((r) => r.data),
};
