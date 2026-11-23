import api from "./api";

/** Categorías de la carta configurables por sede (panel del administrador de sede). */
export const categoriaService = {
  /** GET /api/admin/categorias — categorías de la sede (ocultas incluidas) con `total_productos`. */
  listar: (sedeId) => api.get("/admin/categorias", { params: sedeId ? { sede_id: sedeId } : {} }).then((r) => r.data),

  crear: (sedeId, datos) => api.post("/admin/categorias", { ...datos, ...(sedeId ? { sede_id: sedeId } : {}) }).then((r) => r.data),

  /** PUT — renombrar, descripción y ocultar/mostrar (`activo`). */
  actualizar: (id, datos) => api.put(`/admin/categorias/${id}`, datos).then((r) => r.data),

  /** PATCH — fija el orden de la carta con los ids de TODAS las categorías de la sede. */
  ordenar: (sedeId, ids) => api.patch("/admin/categorias/orden", { ids, ...(sedeId ? { sede_id: sedeId } : {}) }).then((r) => r.data),

  /** DELETE — con productos exige `moverA` (otra categoría de la misma sede). */
  eliminar: (id, moverA) => api.delete(`/admin/categorias/${id}`, { params: moverA ? { mover_a: moverA } : {} }).then((r) => r.data),
};
