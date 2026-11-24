/**
 * Formatos peruanos de contacto e identificación (espejo de backend/app/core/domain/peru.py).
 * Celular: 9 dígitos que empiezan con 9, con prefijo +51 opcional; se guarda normalizado a 9 dígitos.
 * DNI: 8 dígitos. RUC: 11 dígitos (empieza con 10, 15, 16, 17 o 20).
 */

export const EJEMPLO_CELULAR = "987 654 321";
export const MENSAJE_CELULAR = "Ingresa un celular de 9 dígitos que empiece con 9 (ej. 987 654 321).";
export const MENSAJE_TELEFONO_SEDE =
  "Ingresa un celular de 9 dígitos que empiece con 9 (ej. 987 654 321) o un fijo con código de ciudad (ej. 066 312 345).";
export const MENSAJE_DNI = "El DNI debe tener exactamente 8 dígitos.";
export const MENSAJE_RUC = "El RUC debe tener exactamente 11 dígitos y empezar con 10, 15, 16, 17 o 20.";

const soloDigitos = (valor) => String(valor ?? "").replace(/\D/g, "");

function sinPrefijoPais(digitos) {
  for (const prefijo of ["0051", "51"]) {
    const resto = digitos.length - prefijo.length;
    if (digitos.startsWith(prefijo) && (resto === 8 || resto === 9)) return digitos.slice(prefijo.length);
  }
  return digitos;
}

/** "+51 987 654 321" -> "987654321"; null si no es un celular peruano válido. */
export function normalizarCelular(valor) {
  const digitos = sinPrefijoPais(soloDigitos(valor));
  return /^9\d{8}$/.test(digitos) ? digitos : null;
}

/** Celular o fijo con código de ciudad ("066312345"); null si no es válido. */
export function normalizarTelefonoSede(valor) {
  const celular = normalizarCelular(valor);
  if (celular) return celular;
  let digitos = sinPrefijoPais(soloDigitos(valor));
  if (/^[1-8]\d{7}$/.test(digitos)) digitos = `0${digitos}`;
  return /^0[1-8]\d{7}$/.test(digitos) ? digitos : null;
}

export const normalizarDni = (valor) => (/^\d{8}$/.test(soloDigitos(valor)) ? soloDigitos(valor) : null);
export const normalizarRuc = (valor) =>
  /^(10|15|16|17|20)\d{9}$/.test(soloDigitos(valor)) ? soloDigitos(valor) : null;

/** Máscara mientras se escribe: "987654321" -> "987 654 321"; conserva el prefijo "+51 ". */
export function mascaraCelular(entrada) {
  const texto = String(entrada ?? "").trim();
  let digitos = soloDigitos(texto);
  let prefijo = false;
  if (texto.startsWith("+") && digitos.length < 2) return `+${digitos}`;
  if (texto.startsWith("+") || digitos.startsWith("51")) {
    if (digitos.startsWith("51")) {
      prefijo = true;
      digitos = digitos.slice(2);
    }
  }
  const cuerpo = (digitos.slice(0, 9).match(/.{1,3}/g) || []).join(" ");
  if (!prefijo) return cuerpo;
  return cuerpo ? `+51 ${cuerpo}` : "+51";
}

/** Máscara de solo dígitos con tope (DNI: 8, RUC: 11). */
export const mascaraDigitos = (maximo) => (entrada) => soloDigitos(entrada).slice(0, maximo);

/** Teléfono para mostrar: celular "987 654 321", fijo "(066) 312 345"; otro valor se muestra tal cual. */
export function formatearTelefono(valor) {
  if (!valor) return "";
  const celular = normalizarCelular(valor);
  if (celular) return celular.replace(/(\d{3})(\d{3})(\d{3})/, "$1 $2 $3");
  const fijo = normalizarTelefonoSede(valor);
  if (fijo) return fijo.replace(/^(0\d{2})(\d{3})(\d{3})$/, "($1) $2 $3");
  return String(valor);
}

/** Números de prueba de Mercado Pago para Yape: 111111111 a 111111118 (OTP 123456). */
export const esCelularDePrueba = (valor) => /^11111111[1-8]$/.test(soloDigitos(valor));
export const esOtpValido = (valor) => /^\d{6}$/.test(String(valor ?? "").trim());
