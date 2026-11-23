import { componentesLima } from "@/utils/fechaHora";

/** Pasos y anticipación mínima de las reservas (RN-12 / HU-36 CA4: `reserva_anticipacion_min`, 60 min por defecto). */
export const PASO_FRANJA_MIN = 30;
export const ANTICIPACION_RESERVA_MIN = 60;

const dos = (n) => String(n).padStart(2, "0");

function aMinutos(hhmm) {
  const [h, m] = String(hhmm || "").split(":");
  const horas = Number(h);
  const minutos = Number(m);
  return Number.isFinite(horas) && Number.isFinite(minutos) ? horas * 60 + minutos : null;
}

/** Fecha de hoy en Lima como "YYYY-MM-DD" (para `min` del campo de fecha y para saber si se reserva hoy). */
export function hoyLima(ahora = new Date()) {
  const c = componentesLima(ahora);
  return c ? `${c.anio}-${dos(c.mes)}-${dos(c.dia)}` : "";
}

/**
 * Franjas "HH:MM" que se pueden reservar: de la apertura al cierre de la sede, cada 30 min y, si la fecha es hoy,
 * al menos 60 min después de ahora. Se envían al servidor tal cual; para mostrarlas usa `formatearHora12`.
 */
export function generarFranjas({ apertura, cierre, fecha, ahora = new Date(), paso = PASO_FRANJA_MIN, anticipacionMin = ANTICIPACION_RESERVA_MIN }) {
  const inicio = aMinutos(apertura);
  let fin = aMinutos(cierre);
  if (inicio === null || fin === null) return [];
  if (fin < inicio) fin += 24 * 60; // horario que cruza la medianoche
  let minimo = 0;
  if (fecha && fecha === hoyLima(ahora)) {
    const c = componentesLima(ahora);
    minimo = c.hora * 60 + c.minuto + anticipacionMin;
  }
  const franjas = [];
  for (let t = Math.ceil(inicio / paso) * paso; t <= fin; t += paso) {
    if (t < minimo) continue;
    const dia = t % (24 * 60);
    franjas.push(`${dos(Math.floor(dia / 60))}:${dos(dia % 60)}`);
  }
  return franjas;
}
