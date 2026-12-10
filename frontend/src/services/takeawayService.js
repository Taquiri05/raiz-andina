import api from "./api";

export const takeawayService = {
  crear: (data, clave) => api.post("/takeaway", data, {
    headers: clave ? { "Idempotency-Key": clave } : {},
  }).then((r) => r.data),

  consultarEstado: (codigo, tokenSeguimiento) =>
    api
      .get(`/takeaway/estado/${codigo}`, {
        headers: tokenSeguimiento ? { "X-Seguimiento-Token": tokenSeguimiento } : {},
      })
      .then((r) => r.data),

  listar: (params = {}) =>
    api.get("/takeaway", { params }).then((r) => r.data),

  obtener: (id) => api.get(`/takeaway/${id}`).then((r) => r.data),

  actualizarEstado: (id, estado) =>
    api.patch(`/takeaway/${id}/estado`, { estado }).then((r) => r.data),
};
