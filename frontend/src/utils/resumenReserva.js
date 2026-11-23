import { formatearFechaConDia, formatearHora12 } from "./fechaHora.js";
import { formatearNombre } from "./nombres.js";
import { OPCIONES_OCASION } from "./ocasionReserva.js";

/** null si el dato no sirve para mostrarse («undefined», «null», vacío o NaN); así nunca se pinta basura en pantalla. */
export function limpio(valor) {
  if (valor === undefined || valor === null) return null;
  const texto = String(valor).trim();
  if (texto === "" || /\b(undefined|null|NaN)\b/.test(texto)) return null;
  return texto;
}

/** «1 persona» / «4 personas»; null si el número no es válido. */
export function textoPersonas(n) {
  const cantidad = Number(n);
  if (!Number.isInteger(cantidad) || cantidad < 1) return null;
  return cantidad + (cantidad === 1 ? " persona" : " personas");
}

/** Texto amigable del tipo de mesa («Mesa íntima», «Familiar», «Reunión»); null si no se reconoce. */
export function textoTipoMesa(tipo) {
  return OPCIONES_OCASION.find((o) => o.value === tipo)?.label ?? null;
}

/**
 * La respuesta de POST /api/reservas trae código, mesa, fecha, hora y estado, pero no el número de personas ni el tipo:
 * se completan con lo que la persona envió en el formulario. Lo que responde el servidor tiene prioridad.
 */
export function unirConfirmacion(respuesta, enviado) {
  const base = { num_personas: enviado?.num_personas, tipo_ocasion: enviado?.tipo_ocasion };
  const resultado = { ...base };
  for (const [clave, valor] of Object.entries(respuesta || {})) {
    if (valor !== undefined && valor !== null) resultado[clave] = valor;
  }
  return resultado;
}

/**
 * Filas del resumen de una reserva (pantalla «Reserva confirmada» y «Consultar o cancelar»). Cada fila trae su `clave`
 * para que el componente le ponga el icono. Las filas sin dato se omiten en lugar de mostrar «undefined».
 */
export function filasResumen({ reserva, sede, sedeId, incluirNombre = false }) {
  const personas = textoPersonas(reserva?.num_personas);
  const mesa = reserva?.mesa?.numero ?? reserva?.mesa_numero;
  const nombreCrudo = limpio(reserva?.cliente_nombre);
  const nombre = nombreCrudo ? limpio(formatearNombre(nombreCrudo)) : null;
  const filas = [
    { clave: "sede", etiqueta: "Sede", valor: limpio(sede?.nombre) ?? (sedeId ? "Sede " + sedeId : null), apoyo: limpio(sede?.direccion) },
    { clave: "fecha", etiqueta: "Fecha", valor: limpio(formatearFechaConDia(reserva?.fecha)) },
    { clave: "hora", etiqueta: "Hora", valor: limpio(formatearHora12(reserva?.hora)) },
    ...(incluirNombre ? [{ clave: "nombre", etiqueta: "A nombre de", valor: nombre }] : []),
    { clave: "personas", etiqueta: "Personas", valor: personas },
    { clave: "tipo", etiqueta: "Tipo de mesa", valor: textoTipoMesa(reserva?.tipo_ocasion) },
    { clave: "mesa", etiqueta: "Mesa", valor: mesa ? "Mesa #" + mesa : null },
  ];
  return filas.map((f) => ({ ...f, valor: limpio(f.valor), apoyo: limpio(f.apoyo) }));
}
