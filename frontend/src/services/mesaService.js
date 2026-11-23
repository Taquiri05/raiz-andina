import api from "./api";

export const mesaService = {
  /** `{ todas: 1 }` incluye también las mesas desactivadas (panel de administración). */
  listar: (params = {}) => api.get("/mesas", { params }).then((r) => r.data),

  crear: (data) => api.post("/mesas", data).then((r) => r.data),

  actualizar: (id, data) => api.put(`/mesas/${id}`, data).then((r) => r.data),

  cambiarEstado: (id, activo) =>
    api.patch(`/mesas/${id}/estado`, { activo }).then((r) => r.data),
};
