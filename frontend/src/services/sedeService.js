import api from "./api";

export const sedeService = {
  /** GET /api/sedes — Sedes activas, público (RF-MEN-00). */
  listar: () => api.get("/sedes").then((r) => r.data),

  /** GET /api/sedes/admin — Todas las sedes, activas e inactivas (RF-ADM-01). */
  listarAdmin: () => api.get("/sedes/admin").then((r) => r.data),

  crear: (datos) => api.post("/sedes", datos).then((r) => r.data),

  actualizar: (id, datos) => api.put(`/sedes/${id}`, datos).then((r) => r.data),

  /** GET /api/sedes/:id/portadas — fotos de la galería de portada, ordenadas (máximo 5). */
  listarPortadas: (id) => api.get(`/sedes/${id}/portadas`).then((r) => r.data),

  /** POST /api/sedes/:id/portadas — agrega una foto (multipart, campo `imagen`). Devuelve la galería. */
  subirPortada: (id, archivo) => {
    const datos = new FormData();
    datos.append("imagen", archivo);
    return api.post(`/sedes/${id}/portadas`, datos, { headers: { "Content-Type": "multipart/form-data" } }).then((r) => r.data);
  },

  /** DELETE /api/sedes/:id/portadas/:fotoId — quita una foto. Devuelve la galería. */
  quitarPortada: (id, fotoId) => api.delete(`/sedes/${id}/portadas/${fotoId}`).then((r) => r.data),

  /** PATCH /api/sedes/:id/portadas/orden — fija el orden con los ids de TODAS las fotos. */
  ordenarPortadas: (id, ids) => api.patch(`/sedes/${id}/portadas/orden`, { ids }).then((r) => r.data),

  /** PATCH /api/sedes/:id/estado — Activar/desactivar sede (RF-ADM-01). */
  cambiarEstado: (id, activa) => api.patch(`/sedes/${id}/estado`, { activa }).then((r) => r.data),
};
