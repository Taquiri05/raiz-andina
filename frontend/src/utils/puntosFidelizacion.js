/**
 * Datos de «Mis puntos»: el saldo disponible sirve para canjear; los puntos acumulados de los últimos
 * 12 meses sirven para el nivel y alimentan la barra de progreso. Canjear no baja el nivel.
 */
export function resumenPuntos(cuenta) {
  const saldo = Number(cuenta?.saldo_puntos) || 0;
  const acumulados = Number(cuenta?.puntos_12_meses) || 0;
  const hayBarra = Boolean(cuenta?.siguiente_nivel);
  const umbral = Number(cuenta?.umbral_siguiente) || 1;
  return {
    saldo,
    acumulados,
    hayBarra,
    umbral,
    porcentaje: hayBarra ? Math.min(100, Math.round((acumulados / umbral) * 100)) : 100,
    faltantes: Number(cuenta?.puntos_faltantes) || 0,
  };
}
