import api from "./api";

export const adminService = {
  listarAuditoria: (params = {}) => api.get("/admin/auditoria", { params }).then((r) => r.data),
  getDashboard: () => api.get("/admin/dashboard").then((r) => r.data),
  obtenerDashboardVentas: (params = {}) =>
    api.get("/admin/reportes/ventas", { params }).then((r) => r.data),
  exportarDashboardVentas: (params = {}, formato) =>
    api.get("/admin/reportes/ventas/exportar", {
      params: { ...params, formato },
      responseType: "blob",
    }).then((r) => ({
      archivo: r.data,
      nombre: r.headers["content-disposition"]?.match(/filename="?([^";]+)"?/)?.[1],
    })),
  solicitarExportacionVentas: (params = {}, formato) =>
    api.post("/admin/reportes/ventas/exportar/solicitudes", { ...params, formato }).then((r) => r.data),
  estadoExportacionVentas: (solicitudId) =>
    api.get(`/admin/reportes/ventas/exportar/solicitudes/${solicitudId}`).then((r) => r.data),
  descargarExportacionVentas: (solicitudId) =>
    api.get(`/admin/reportes/ventas/exportar/solicitudes/${solicitudId}/descargar`, { responseType: "blob" })
      .then((r) => ({
        archivo: r.data,
        nombre: r.headers["content-disposition"]?.match(/filename="?([^";]+)"?/)?.[1],
      })),

  getConfiguracion: () => api.get("/admin/configuracion").then((r) => r.data),

  actualizarConfiguracion: (data) =>
    api.put("/admin/configuracion", data).then((r) => r.data),

  /** GET /api/admin/parametros — Parámetros del sistema, solo SUPER_ADMIN (RF-ADM-06). */
  listarParametros: () => api.get("/admin/parametros").then((r) => r.data),

  /** PUT /api/admin/parametros/:id — Cambia el valor de un parámetro (RF-ADM-06). */
  actualizarParametro: (id, valor) =>
    api.put(`/admin/parametros/${id}`, { valor }).then((r) => r.data),

  /** GET /api/admin/pedidos — Pedidos de la sede, filtrable y paginado con page/page_size (RF-PED-07). */
  listarPedidos: (params = {}) => api.get("/admin/pedidos", { params }).then((r) => r.data),

  /** POST /api/admin/pagos/:id/reembolso — Reembolso total de un pago en línea (HU-30). */
  reembolsarPago: (pagoId, motivo) =>
    api.post(`/admin/pagos/${pagoId}/reembolso`, motivo ? { motivo } : {}).then((r) => r.data),

  /** POST /api/admin/pagos/:id/devolucion-manual — Registra que el dinero se devolvió por fuera de la pasarela (V18). */
  devolucionManual: (pagoId, motivo) => api.post(`/admin/pagos/${pagoId}/devolucion-manual`, { motivo }).then((r) => r.data),

  /** GET /api/admin/pedidos/:id — Detalle completo (RF-PED-07). */
  obtenerPedido: (id) => api.get(`/admin/pedidos/${id}`).then((r) => r.data),

  /** GET /api/admin/alertas-demora — Alertas de pedido demorado del día (HU-25, HU-35). */
  listarAlertasDemora: (sedeId, paginacion = {}) =>
    api
      .get("/admin/alertas-demora", { params: { ...(sedeId ? { sede_id: sedeId } : {}), ...paginacion } })
      .then((r) => r.data),
};
