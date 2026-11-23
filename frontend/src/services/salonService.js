import api from "./api";

/** API del salón: mesas, cuentas y pedidos en mesa (ADR-13). La sede sale del JWT. */
export const salonService = {
  listarMesas: () => api.get("/mesas/salon").then((r) => r.data),
  liberarMesa: (mesaId) => api.post(`/mesas/${mesaId}/liberar`).then((r) => r.data),

  listarCuentas: (estado) =>
    api.get("/cuentas", { params: estado ? { estado } : {} }).then((r) => r.data),
  obtenerCuenta: (cuentaId) => api.get(`/cuentas/${cuentaId}`).then((r) => r.data),
  abrirCuenta: (datos) => api.post("/cuentas", datos).then((r) => r.data),
  cerrarCuenta: (cuentaId, metodo) =>
    api.post(`/cuentas/${cuentaId}/cierre`, { metodo }).then((r) => r.data),

  tomarPedido: (cuentaId, items, notas) =>
    api.post(`/cuentas/${cuentaId}/pedidos`, { items, notas: notas || null }).then((r) => r.data),
  enviarACocina: (pedidoId) => api.post(`/pedidos/${pedidoId}/enviar-cocina`).then((r) => r.data),
  cancelarPedido: (pedidoId) => api.post(`/pedidos/${pedidoId}/cancelar`).then((r) => r.data),
  entregarPedido: (pedidoId) =>
    api.patch(`/pedidos/${pedidoId}/estado`, { estado: "ENTREGADO" }).then((r) => r.data),

  /** Reservas del día (HU-39): el Mozo y el Administrador de Sede las consultan. */
  listarReservasDelDia: (fecha) => api.get("/reservas", { params: { fecha } }).then((r) => r.data),
  /** Agenda de reservas de la sede de cualquier día (RF-RES-08): ordenada y paginada en el servidor. */
  listarAgenda: (params) => api.get("/reservas/agenda", { params }).then((r) => r.data),
  confirmarReserva: (reservaId) =>
    api.patch(`/reservas/${reservaId}/estado`, { estado: "confirmada" }).then((r) => r.data),
  marcarAsistio: (reservaId) => api.post(`/reservas/${reservaId}/asistio`).then((r) => r.data),
  marcarNoShow: (reservaId) => api.post(`/reservas/${reservaId}/no-show`).then((r) => r.data),
};
