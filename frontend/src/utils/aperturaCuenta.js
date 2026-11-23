import { formatearHora12 } from "./fechaHora.js";
import { textoTiempoKds } from "./tiempoKds.js";

/**
 * Hora de apertura de una cuenta («7:30 p. m.») y el tiempo transcurrido («hace 12 min»), a partir del ISO que envía el
 * servidor (hora de Lima sin zona). Devuelve null si no hay dato.
 */
export function aperturaCuenta(abiertaAt, ahora = Date.now()) {
  if (!abiertaAt) return null;
  const conZona = /(Z|[+-]\d\d:\d\d)$/.test(abiertaAt) ? abiertaAt : abiertaAt + "-05:00";
  const minutos = Math.floor((ahora - new Date(conZona).getTime()) / 60000);
  return { hora: formatearHora12(abiertaAt), hace: Number.isFinite(minutos) && minutos >= 0 ? textoTiempoKds(minutos) : null };
}
