/**
 * Traduce los códigos técnicos de Mercado Pago (`status_detail`, `cause`, etc.) a mensajes claros en español.
 * Nunca devuelve un código crudo: lo que no reconoce se resume en un mensaje genérico amable.
 */
const GENERICO = "No pudimos completar el pago. Reintenta o prueba con otro método.";

const REGLAS = [
  [/not_group_by_caller|payment_method_not_allowed|invalid_payment_method|method.*(unavailable|not.*(found|allowed|supported))/i, "Este método no está disponible por ahora, prueba con otro."],
  [/insufficient_amount|insufficient_funds/i, "La tarjeta no tiene fondos suficientes. Prueba con otra tarjeta u otro método."],
  [/bad_filled_(card|date|security|other)|invalid_(card|expiration|security|cvv)|card_number|expiration|security_code/i, "Revisa los datos de la tarjeta (número, vencimiento y código) e inténtalo de nuevo."],
  [/call_for_authorize|authorize/i, "Tu banco necesita que autorices este pago. Llámalo o prueba con otro método."],
  [/card_disabled|disabled/i, "La tarjeta está desactivada. Actívala con tu banco o prueba con otra."],
  [/max_attempts/i, "Superaste el máximo de intentos con esta tarjeta. Prueba con otro método."],
  [/duplicated/i, "Ya se envió un pago igual hace un momento. Revisa el seguimiento de tu pedido."],
  [/high_risk|blacklist|fraud/i, "Por seguridad no pudimos aprobar este pago. Prueba con otro método."],
  [/rejected|other_reason|by_bank|bank/i, "El banco rechazó el pago. Prueba con otra tarjeta u otro método."],
  [/otp|token|yape/i, "No pudimos validar tu código de Yape. Genera uno nuevo en la app y vuelve a intentar."],
  [/timeout|network|fetch|failed to|red\b/i, "No pudimos conectar con el sistema de pago. Revisa tu conexión y reintenta."],
];

const parecePlanoTecnico = (texto) => /^[A-Za-z0-9_.:-]+$/.test(texto) && /[_.:]/.test(texto);
const pareceIngles = (texto) => /\b(the|payment|invalid|error|failed|not|card|user|caller|group)\b/i.test(texto) && !/[áéíóúñ¿¡]/i.test(texto);

export function mensajeErrorPago(entrada) {
  const texto = String(entrada ?? "").trim();
  if (!texto) return GENERICO;
  for (const [patron, mensaje] of REGLAS) if (patron.test(texto)) return mensaje;
  if (parecePlanoTecnico(texto) || pareceIngles(texto)) return GENERICO;
  return texto;
}
