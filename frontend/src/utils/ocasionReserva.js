/**
 * Tipos de ocasión reales de las mesas (familiar, romántica, reunión) y cuántas personas admite cada uno.
 * El servidor asigna una mesa del mismo tipo con capacidad suficiente; esta tabla solo evita combinaciones incoherentes
 * (por ejemplo «Familiar, mesas para 4 o más» con una sola persona). No existe un tipo individual: para 1 o 2 personas
 * se usa la mesa íntima (la más pequeña).
 */
export const MAX_PERSONAS_RESERVA = 30;
/** Capacidad máxima de una mesa (espejo de CAPACIDAD_MAXIMA_MESA del servidor, que es quien la hace cumplir). */
export const CAPACIDAD_MAXIMA_MESA = 20;

export const OPCIONES_OCASION = [
  { value: "romantica", label: "Mesa íntima", descripcion: "Mesa pequeña para 1 o 2 personas", min: 1, max: 2, nota: "Solo para 1 o 2 personas" },
  { value: "familiar", label: "Familiar", descripcion: "Mesas para 3 o más personas", min: 3, max: MAX_PERSONAS_RESERVA, nota: "Desde 3 personas" },
  { value: "reunion", label: "Reunión", descripcion: "Mesas amplias para 6 o más personas", min: 6, max: MAX_PERSONAS_RESERVA, nota: "Desde 6 personas" },
];

export function ocasionCompatible(opcion, personas) {
  const n = Number(personas);
  return Number.isFinite(n) && n >= opcion.min && n <= opcion.max;
}

/** Tipo que se preselecciona para ese número de personas: 1-2 íntima, 3-5 familiar, 6 o más reunión. */
export function ocasionSugerida(personas) {
  const n = Number(personas);
  if (!Number.isFinite(n) || n <= 2) return "romantica";
  return n >= 6 ? "reunion" : "familiar";
}
