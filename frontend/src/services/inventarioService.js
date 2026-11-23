import api from "./api";

/** API de Inventario. El backend determina la sede del ADMIN_SEDE desde JWT. */
export const inventarioService = {
  listarInsumos: (sedeId) =>
    api.get("/inventario/insumos", { params: sedeId ? { sede_id: sedeId } : {} }).then((r) => r.data),
  crearInsumo: (datos) => api.post("/inventario/insumos", datos).then((r) => r.data),
  actualizarInsumo: (id, datos) => api.put(`/inventario/insumos/${id}`, datos).then((r) => r.data),
  reponer: (id, datos) => api.post(`/inventario/insumos/${id}/reposiciones`, datos).then((r) => r.data),
  ajustar: (id, datos) => api.post(`/inventario/insumos/${id}/ajustes`, datos).then((r) => r.data),
  listarMovimientos: (params = {}) => api.get("/inventario/movimientos", { params }).then((r) => r.data),
  resumenMovimientos: (params = {}) => api.get("/inventario/movimientos/resumen", { params }).then((r) => r.data),
  /** Kardex .xlsx del periodo (el servidor valida el rango y la sede). Devuelve `{ blob, nombre }`. */
  descargarKardex: async (params) => {
    const r = await api.get("/inventario/kardex/excel", { params, responseType: "blob" });
    const nombre = /filename="?([^";]+)"?/.exec(r.headers?.["content-disposition"] || "")?.[1] || "kardex.xlsx";
    return { blob: r.data, nombre };
  },
  obtenerReceta: (productoId) => api.get(`/inventario/productos/${productoId}/receta`).then((r) => r.data),
  catalogo: () => api.get("/inventario/catalogo").then((r) => r.data),
  crearLote: (datos) => api.post("/inventario/insumos/lote", datos).then((r) => r.data),
  reactivar: (id) => api.post(`/inventario/insumos/${id}/reactivar`).then((r) => r.data),
  /** `categoriaIds` es una lista: se envía como categoria_id repetido (?categoria_id=1&categoria_id=2). */
  productosDesdeCarta: (categoriaIds, sedeId) => {
    const params = new URLSearchParams();
    [].concat(categoriaIds).forEach((id) => params.append("categoria_id", id));
    if (sedeId) params.append("sede_id", sedeId);
    return api.get("/inventario/desde-carta/productos", { params }).then((r) => r.data);
  },
  crearDesdeCarta: (datos) => api.post("/inventario/desde-carta", datos).then((r) => r.data),
  guardarReceta: (productoId, ingredientes) =>
    api.put(`/inventario/productos/${productoId}/receta`, { ingredientes }).then((r) => r.data),
};
