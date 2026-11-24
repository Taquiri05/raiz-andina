/**
 * Modo prueba de pagos (VITE_MP_MODO_PRUEBA). Por defecto: activo en desarrollo, inactivo en producción.
 * Activo: se permiten los celulares de prueba de Mercado Pago en Yape y se muestran las ayudas de datos de prueba.
 * Inactivo: nada de eso aparece y la validación es estricta.
 */
export function leerModoPrueba(valor, enDesarrollo) {
  const texto = String(valor ?? "").trim().toLowerCase();
  if (texto === "true" || texto === "1") return true;
  if (texto === "false" || texto === "0") return false;
  return Boolean(enDesarrollo);
}

export const MODO_PRUEBA_PAGOS = leerModoPrueba(import.meta.env.VITE_MP_MODO_PRUEBA, import.meta.env.DEV);

export const DATOS_PRUEBA_YAPE = { celular: "111111111", otp: "123456" };
export const TARJETA_PRUEBA = {
  numero: "5031 7557 3453 0604",
  vencimiento: "11/30",
  cvv: "123",
  titular: "APRO",
  documento: "DNI 12345678",
};
