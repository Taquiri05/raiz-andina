// =============================================================================
// utils/fechaHora.js — ÚNICO helper de presentación de horas y fechas con hora.
//
// Formato de 12 horas "h:mm a. m." / "p. m." y siempre en hora de Perú (America/Lima), sin importar la
// zona del navegador o de la PC. Solo es presentación: la API y la base de datos siguen en ISO / 24 h.
//
// Convención de los datos del backend:
//  * "HH:MM" o "HH:MM:SS"                  -> hora de pared de Lima (columnas TIME).
//  * "YYYY-MM-DDTHH:MM:SS" sin zona         -> hora de pared de Lima (columnas DATETIME): se toma tal cual.
//  * ISO con "Z" o con desfase "+hh:mm"     -> instante real: se convierte a America/Lima.
// =============================================================================

export const ZONA_LIMA = "America/Lima";

const TIENE_ZONA = /(Z|[+-]\d{2}:?\d{2})$/i;
const FECHA_HORA = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?/;
const SOLO_FECHA = /^(\d{4})-(\d{2})-(\d{2})$/;
const SOLO_HORA = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/;

const dosDigitos = (n) => String(n).padStart(2, "0");

const formatoLima = new Intl.DateTimeFormat("en-GB", {
  timeZone: ZONA_LIMA,
  hourCycle: "h23",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

/** Componentes de un instante (Date) vistos en America/Lima. */
function componentesDeInstante(fecha) {
  const partes = Object.fromEntries(formatoLima.formatToParts(fecha).map((p) => [p.type, p.value]));
  return {
    anio: Number(partes.year),
    mes: Number(partes.month),
    dia: Number(partes.day),
    hora: Number(partes.hour) % 24,
    minuto: Number(partes.minute),
    segundo: Number(partes.second),
  };
}

/**
 * Descompone un valor en { anio, mes, dia, hora, minuto, segundo } de Lima (campos null si no vienen).
 * Devuelve null si no se reconoce.
 */
export function componentesLima(valor) {
  if (valor === null || valor === undefined || valor === "") return null;
  if (valor instanceof Date) return Number.isNaN(valor.getTime()) ? null : componentesDeInstante(valor);
  const texto = String(valor).trim();

  const soloHora = SOLO_HORA.exec(texto);
  if (soloHora) {
    return { anio: null, mes: null, dia: null, hora: Number(soloHora[1]), minuto: Number(soloHora[2]), segundo: Number(soloHora[3] || 0) };
  }
  const soloFecha = SOLO_FECHA.exec(texto);
  if (soloFecha) {
    return { anio: Number(soloFecha[1]), mes: Number(soloFecha[2]), dia: Number(soloFecha[3]), hora: null, minuto: null, segundo: null };
  }
  const completa = FECHA_HORA.exec(texto);
  if (!completa) return null;
  if (TIENE_ZONA.test(texto)) {
    const instante = new Date(texto);
    return Number.isNaN(instante.getTime()) ? null : componentesDeInstante(instante);
  }
  return {
    anio: Number(completa[1]), mes: Number(completa[2]), dia: Number(completa[3]),
    hora: Number(completa[4]), minuto: Number(completa[5]), segundo: Number(completa[6] || 0),
  };
}

/** 0 -> "12:00 a. m.", 12 -> "12:00 p. m.", 13:05 -> "1:05 p. m.". Con `segundos`: "9:05:33 p. m.". */
function hora12({ hora, minuto, segundo }, conSegundos = false) {
  const sufijo = hora >= 12 ? "p. m." : "a. m.";
  const h = hora % 12 === 0 ? 12 : hora % 12;
  const resto = conSegundos ? `:${dosDigitos(segundo)}` : "";
  return `${h}:${dosDigitos(minuto)}${resto} ${sufijo}`;
}

const fechaCorta = ({ anio, mes, dia }) => `${dosDigitos(dia)}/${dosDigitos(mes)}/${anio}`;

/** Hora en 12 h: "21:05", "21:05:00" o un ISO -> "9:05 p. m.". Vacío si no hay hora. */
export function formatearHora12(valor) {
  const c = componentesLima(valor);
  return c && c.hora !== null ? hora12(c) : "";
}

/** Fecha corta "09/11/2026" desde "YYYY-MM-DD" o un ISO (en hora de Lima). */
export function formatearFechaLima(valor) {
  const c = componentesLima(valor);
  return c && c.anio !== null ? fechaCorta(c) : "";
}

/** Fecha con hora: "09/11/2026, 9:05 p. m.". */
export function formatearFechaHora12(valor) {
  const c = componentesLima(valor);
  if (!c || c.anio === null || c.hora === null) return "";
  return `${fechaCorta(c)}, ${hora12(c)}`;
}

/** Igual que la anterior pero mostrando segundos (auditoría): "09/11/2026, 9:05:33 p. m.". */
export function formatearFechaHora12ConSegundos(valor) {
  const c = componentesLima(valor);
  if (!c || c.anio === null || c.hora === null) return "";
  return `${fechaCorta(c)}, ${hora12(c, true)}`;
}

/** Rango de horario de atención: "11:00 a. m. – 10:00 p. m.". */
export function formatearHorario12(apertura, cierre) {
  const a = formatearHora12(apertura);
  const c = formatearHora12(cierre);
  return a && c ? `${a} – ${c}` : a || c;
}

/** Día de la semana en minúscula ("jueves") de una fecha civil "YYYY-MM-DD" o ISO; vacío si no se reconoce. */
export function nombreDiaSemana(valor) {
  const c = componentesLima(valor);
  if (!c || c.anio === null) return "";
  return new Date(Date.UTC(c.anio, c.mes - 1, c.dia, 12)).toLocaleDateString("es-PE", { weekday: "long", timeZone: "UTC" });
}

/** Fecha corta con el día de la semana: "09/11/2026 (lunes)". El día se calcula sobre la fecha civil, sin husos horarios. */
export function formatearFechaConDia(valor) {
  const c = componentesLima(valor);
  if (!c || c.anio === null) return "";
  const dia = new Date(Date.UTC(c.anio, c.mes - 1, c.dia, 12)).toLocaleDateString("es-PE", { weekday: "long", timeZone: "UTC" });
  return fechaCorta(c) + " (" + dia + ")";
}
