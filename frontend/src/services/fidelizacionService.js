import api from "./api";

/** API de Fidelización (HU-41, HU-42, HU-43). La identidad del cliente sale del JWT. */
export const fidelizacionService = {
  miCuenta: () => api.get("/fidelizacion/mi-cuenta").then((r) => r.data),
  movimientos: (pagina = 1, porPagina = 10) =>
    api.get("/fidelizacion/movimientos", { params: { pagina, por_pagina: porPagina } }).then((r) => r.data),
  catalogo: () => api.get("/fidelizacion/catalogo").then((r) => r.data),
  canjear: (catalogoId) => api.post("/fidelizacion/canjes", { catalogo_id: catalogoId }).then((r) => r.data),
  cupones: (estado) =>
    api.get("/fidelizacion/cupones", { params: estado ? { estado } : {} }).then((r) => r.data),
  validarCupon: (codigo, subtotal) =>
    api.post("/fidelizacion/cupones/validar", { codigo, subtotal: Number(subtotal).toFixed(2) }).then((r) => r.data),

  /** Súper Administrador (HU-43) */
  catalogoAdmin: () => api.get("/admin/fidelizacion/catalogo").then((r) => r.data),
  crearItem: (datos) => api.post("/admin/fidelizacion/catalogo", datos).then((r) => r.data),
  editarItem: (id, datos) => api.put(`/admin/fidelizacion/catalogo/${id}`, datos).then((r) => r.data),
  cambiarEstadoItem: (id, activo) =>
    api.patch(`/admin/fidelizacion/catalogo/${id}/estado`, { activo }).then((r) => r.data),
  niveles: () => api.get("/admin/fidelizacion/niveles").then((r) => r.data),
  guardarNiveles: (datos) => api.put("/admin/fidelizacion/niveles", datos).then((r) => r.data),
};
