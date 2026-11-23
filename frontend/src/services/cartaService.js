import api from "./api";

export const cartaService = {
  /** GET /api/categorias?sede_id=X — carta agrupada por categoría (RF-MEN-01). */
  getCategorias: (sedeId) =>
    api
      .get("/categorias", { params: sedeId ? { sede_id: sedeId } : {} })
      .then((r) => r.data),

  /** GET /api/recomendado-del-dia?sede_id=X — plato recomendado de HOY (sin caché; `platillo` puede ser null). */
  getRecomendadoDelDia: (sedeId) =>
    api.get("/recomendado-del-dia", { params: { sede_id: sedeId } }).then((r) => r.data),

  /** PUT /api/platillos/:id/etiquetas — reemplaza el conjunto de etiquetas (HU-13). */
  asignarEtiquetas: (id, etiquetas) =>
    api.put(`/platillos/${id}/etiquetas`, { etiquetas }).then((r) => r.data),

  /** PUT /api/admin/recomendado-del-dia — elige (o reemplaza) el recomendado de hoy de la sede (HU-14). */
  elegirRecomendado: (productoId, sedeId) =>
    api.put("/admin/recomendado-del-dia", { producto_id: productoId, sede_id: sedeId }).then((r) => r.data),

  quitarRecomendado: (sedeId) =>
    api.delete("/admin/recomendado-del-dia", { params: { sede_id: sedeId } }).then((r) => r.data),

  /** Favoritos (HU-15): solo CLIENTE con sesión; PUT y DELETE son idempotentes. */
  getFavoritos: (sedeId) => api.get("/favoritos", { params: { sede_id: sedeId } }).then((r) => r.data),
  marcarFavorito: (productoId) => api.put(`/favoritos/${productoId}`).then((r) => r.data),
  quitarFavorito: (productoId) => api.delete(`/favoritos/${productoId}`).then((r) => r.data),

  /** Calificaciones (HU-16, RN-14): qué puede calificar el cliente en la sede y qué ya calificó. */
  getMisCalificaciones: (sedeId) => api.get("/calificaciones/mias", { params: { sede_id: sedeId } }).then((r) => r.data),
  calificarPlatillo: (productoId, estrellas) =>
    api.put(`/platillos/${productoId}/calificacion`, { estrellas }).then((r) => r.data),

  getPlatillos: (params = {}) =>
    api.get("/platillos", { params }).then((r) => r.data),

  crearCategoria: (data) => api.post("/categorias", data).then((r) => r.data),

  actualizarCategoria: (id, data) =>
    api.put(`/categorias/${id}`, data).then((r) => r.data),

  eliminarCategoria: (id) =>
    api.delete(`/categorias/${id}`).then((r) => r.data),

  crearPlatillo: (data) => api.post("/platillos", data).then((r) => r.data),

  actualizarPlatillo: (id, data) =>
    api.put(`/platillos/${id}`, data).then((r) => r.data),

  cambiarEstadoPlatillo: (id, activo) =>
    api.patch(`/platillos/${id}/estado`, { activo }).then((r) => r.data),

  /** PATCH /api/platillos/:id/agotado — marcar/desmarcar agotado manual (RF-MEN-05). */
  marcarAgotado: (id, agotadoManual) =>
    api.patch(`/platillos/${id}/agotado`, { agotado_manual: agotadoManual }).then((r) => r.data),

  /** POST /api/platillos/:id/imagen — sube la foto a Cloudinary (RF-MEN-04).
   * Se quita el Content-Type por defecto (json) para que el navegador arme
   * el multipart/form-data con el boundary correcto. */
  subirImagenPlatillo: (id, archivo) => {
    const formData = new FormData();
    formData.append("imagen", archivo);
    return api
      .post(`/platillos/${id}/imagen`, formData, { headers: { "Content-Type": undefined } })
      .then((r) => r.data);
  },
};
