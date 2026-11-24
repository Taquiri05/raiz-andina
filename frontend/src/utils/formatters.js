export function formatearPrecio(valor) {
  return new Intl.NumberFormat("es-PE", {
    style: "currency",
    currency: "PEN",
  }).format(valor ?? 0);
}

// Fechas siempre dd/mm/aaaa en hora de Lima (ver utils/fechaHora.js).
export { formatearFechaLima as formatearFecha, formatearFechaLima as formatearFechaCorta } from "./fechaHora";

// Las horas y fechas con hora viven en utils/fechaHora.js (12 h, America/Lima). Estos nombres se conservan.
export { formatearHora12 as formatearHora, formatearFechaHora12 as formatearDateTime } from "./fechaHora";
