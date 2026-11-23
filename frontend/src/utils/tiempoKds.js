/**
 * Tiempo de espera en el tablero de cocina (KDS).
 * Umbrales en minutos: el tiempo objetivo coincide con el valor por defecto de `pedido_alerta_min` (RF-PED-11, 15 min),
 * así el rojo del tablero y la alerta de demora del administrador cuentan el mismo tiempo.
 */
export const MIN_ATENCION_KDS = 10; // ámbar: se acerca al tiempo objetivo
export const MIN_OBJETIVO_KDS = 15; // rojo: solo cuando se pasa del tiempo objetivo
export const MIN_ANTIGUO_KDS = 24 * 60; // desde 24 h es un pedido olvidado, no una alerta

/** Un pedido con más de 24 h desde su creación es «antiguo»: no se mezcla con los activos. */
export function esPedidoAntiguoKds(pedido) {
  return (Number(pedido?.minutosTranscurridos) || 0) >= MIN_ANTIGUO_KDS;
}

/** «recién», «hace 12 min», «hace 1 h 32 min», «hace 1 día». */
export function textoTiempoKds(minutos) {
  const m = Math.max(0, Math.floor(Number(minutos) || 0));
  if (m < 1) return "recién";
  if (m >= MIN_ANTIGUO_KDS) {
    const dias = Math.floor(m / MIN_ANTIGUO_KDS);
    return `hace ${dias} ${dias === 1 ? "día" : "días"}`;
  }
  if (m >= 60) {
    const horas = Math.floor(m / 60);
    const resto = m % 60;
    return resto === 0 ? `hace ${horas} h` : `hace ${horas} h ${resto} min`;
  }
  return `hace ${m} min`;
}

/** Nivel visual: normal (sin color), atencion (ámbar), demorado (rojo) o antiguo (gris). */
export function nivelTiempoKds(minutos) {
  const m = Number(minutos) || 0;
  if (m >= MIN_ANTIGUO_KDS) return "antiguo";
  if (m >= MIN_OBJETIVO_KDS) return "demorado";
  if (m >= MIN_ATENCION_KDS) return "atencion";
  return "normal";
}
