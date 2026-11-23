import api from "./api";

/** Cabecera propia del invitado; el cliente con sesión usa su JWT (lo agrega el interceptor). */
const cabecera = (token) => (token ? { headers: { "X-Reserva-Token": token } } : {});

export const reservaService = {
  crear: (data) => api.post("/reservas", data).then((r) => r.data),

  getDisponibilidad: (params) =>
    api.get("/reservas/disponibilidad", { params }).then((r) => r.data),

  listar: (params = {}) =>
    api.get("/reservas", { params }).then((r) => r.data),

  obtener: (id) => api.get(`/reservas/${id}`).then((r) => r.data),

  actualizarEstado: (id, estado) =>
    api.patch(`/reservas/${id}/estado`, { estado }).then((r) => r.data),

  cancelar: (codigo_confirmacion) =>
    api.post("/reservas/cancelar", { codigo_confirmacion }).then((r) => r.data),

  consultarPorCodigo: (codigo, token) =>
    api
      .get(`/reservas/codigo/${encodeURIComponent(codigo)}`, cabecera(token))
      .then((r) => r.data),

  cancelarPorCodigo: (codigo, token) =>
    api
      .post(`/reservas/codigo/${encodeURIComponent(codigo)}/cancelar`, null, cabecera(token))
      .then((r) => r.data),

  misReservas: (params = {}) =>
    api.get("/reservas/mis-reservas", { params }).then((r) => r.data),
};
