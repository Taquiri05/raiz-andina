/**
 * Listas de administración con inactivos ocultos por defecto.
 * `estaActivo(elemento)` dice si el elemento está activo; `verInactivos` es el estado del interruptor.
 * El interruptor solo existe cuando hay al menos un inactivo (`hayInactivos`).
 */
export function separarInactivos(lista, estaActivo, verInactivos) {
  const items = Array.isArray(lista) ? lista : [];
  const inactivos = items.filter((elemento) => !estaActivo(elemento)).length;
  return {
    visibles: verInactivos ? items : items.filter(estaActivo),
    inactivos,
    hayInactivos: inactivos > 0,
  };
}

/** Texto del interruptor: «Ver inactivos (2)» / «Ver inactivas (1)»; `genero` es "m" o "f". */
export function etiquetaInterruptor(genero, inactivos) {
  return `Ver ${genero === "f" ? "inactivas" : "inactivos"} (${inactivos})`;
}
