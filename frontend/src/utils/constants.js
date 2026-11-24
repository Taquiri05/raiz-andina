export const TIPOS_OCASION = [
  { value: "familiar", label: "Familiar", descripcion: "Mesas para 4+ personas" },
  { value: "romantica", label: "Romántica", descripcion: "Ambiente íntimo para 2" },
  { value: "reunion", label: "Reunión", descripcion: "Mesas amplias para 6+ personas" },
];

export const ESTADOS_RESERVA = {
  pendiente: { label: "Pendiente", color: "bg-brand-gold text-brand-ink" },
  confirmada: { label: "Confirmada", color: "bg-brand-surface text-brand-success border border-brand-success" },
  completada: { label: "Completada", color: "bg-brand-surface text-brand-ink border border-brand-line" },
  cancelada: { label: "Cancelada", color: "bg-brand-surface text-brand-error border border-brand-error" },
};

export const ESTADOS_PEDIDO = {
  recibido: { label: "Recibido", color: "bg-brand-gold text-brand-ink" },
  en_preparacion: { label: "En preparación", color: "bg-brand-orange-light text-brand-ink" },
  listo: { label: "Listo", color: "bg-brand-surface text-brand-success border border-brand-success" },
  entregado: { label: "Entregado", color: "bg-brand-surface text-brand-success border border-brand-success" },
  cancelado: { label: "Cancelado", color: "bg-brand-surface text-brand-error border border-brand-error" },
};

export const TRANSICIONES_RESERVA = {
  pendiente: ["confirmada", "cancelada"],
  confirmada: ["completada", "cancelada"],
};

export const TRANSICIONES_PEDIDO = {
  recibido: ["en_preparacion", "cancelado"],
  en_preparacion: ["listo"],
  listo: ["entregado"],
};

// Los 4 roles del backend (Paso 1): CLIENTE se autogestiona (registro
// público); COCINA y ADMIN_SEDE quedan atados a una sede (`sede_id` del
// JWT); SUPER_ADMIN no tiene restricción de sede (ADR-09: tres experiencias
// por rol — Cliente / Cocina-Administrador de Sede / Súper Admin).
export const ROLES = {
  CLIENTE: "CLIENTE",
  COCINA: "COCINA",
  ADMIN_SEDE: "ADMIN_SEDE",
  SUPER_ADMIN: "SUPER_ADMIN",
  MOZO: "MOZO",
};

// Roles con acceso al panel operativo de una sede (tablero de cocina,
// productos, pedidos de esa sede).
export const ROLES_PANEL_SEDE = [ROLES.COCINA, ROLES.ADMIN_SEDE];

// Columnas del tablero de cocina (RF-KDS-01), en su orden de flujo. Estos
// son los estados del módulo Pedidos (RF-PED-04, mayúsculas) — no confundir
// con `ESTADOS_PEDIDO`/`TRANSICIONES_PEDIDO` de arriba, que son del flujo
// heredado de takeaway (minúsculas, Paso 1-7).
export const COLUMNAS_KDS = [
  { estado: "RECIBIDO", titulo: "Recibido", siguiente: "EN_PREPARACION" },
  { estado: "EN_PREPARACION", titulo: "En preparación", siguiente: "LISTO" },
  { estado: "LISTO", titulo: "Listo", siguiente: null },
];

export const MODALIDAD_LABELS = {
  DELIVERY: "Delivery",
  RECOJO: "Recojo en sede",
  EN_MESA: "En mesa",
};

// Estados del pedido para el seguimiento del cliente (RF-PED-05) — mismos
// valores en mayúsculas del módulo `/api/pedidos` que `COLUMNAS_KDS`, pero
// acá se necesitan también ENTREGADO/CANCELADO (fuera del alcance del
// tablero de cocina).
export const ESTADOS_PEDIDO_CLIENTE = {
  RECIBIDO: { label: "Recibido", color: "bg-brand-gold text-brand-ink" },
  EN_PREPARACION: { label: "En preparación", color: "bg-brand-orange-light text-brand-ink" },
  LISTO: { label: "Listo", color: "bg-brand-surface text-brand-success border border-brand-success" },
  ENTREGADO: { label: "Entregado", color: "bg-brand-surface text-brand-success border border-brand-success" },
  CANCELADO: { label: "Cancelado", color: "bg-brand-surface text-brand-error border border-brand-error" },
};

export const PASOS_SEGUIMIENTO_PEDIDO = ["RECIBIDO", "EN_PREPARACION", "LISTO", "ENTREGADO"];

// Estados de pago (RF-PAG-01 a 03) — el mismo enum que `pedidos.estado_pago`
// y `pagos.estado` en el backend.
export const ESTADOS_PAGO = {
  PENDIENTE: { label: "Pago pendiente", variant: "warning" },
  CONFIRMADO: { label: "Pago confirmado", variant: "success" },
  FALLIDO: { label: "Pago fallido", variant: "danger" },
  REEMBOLSADO: { label: "Reembolsado", variant: "info" },
};

export const METODOS_PAGO = {
  TARJETA: "Tarjeta",
  YAPE: "Yape",
  PAGOEFECTIVO: "PagoEfectivo",
};
