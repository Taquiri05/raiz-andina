// Costo unitario opcional (S/) de las entradas de inventario: lógica pura, sin React.

const lleno = (t) => String(t ?? "").trim() !== "";

/** Mensaje de error del costo, o "" si es válido. Vacío es válido: el costo es opcional. */
export function errorCosto(texto) {
  if (!lleno(texto)) return "";
  const n = Number(String(texto).trim());
  if (!Number.isFinite(n)) return "Escribe un monto válido, por ejemplo 12.50.";
  if (n < 0) return "El costo no puede ser negativo.";
  if (n >= 100000000) return "El costo es demasiado grande.";
  return "";
}

/** Valor para la API: texto limpio o `undefined` si se dejó vacío (así no se envía el campo). */
export const costoParaApi = (texto) => (lleno(texto) ? String(texto).trim() : undefined);

/** «S/ 12.50» con formato peruano; sin valor, «—» (aún no hay costos registrados). */
export function formatearSoles(valor) {
  if (valor === null || valor === undefined || valor === "" || !Number.isFinite(Number(valor))) return "—";
  return "S/ " + Number(valor).toLocaleString("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
