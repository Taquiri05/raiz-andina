import { normalizarTexto } from "@/utils/busqueda";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { formatearTelefono } from "@/utils/peru";

/**
 * Cuentas de personal del Súper Admin: funciones puras (etiquetas, filtros, resumen y lectura de los avisos del servidor).
 * Los códigos de rol (ADMIN_SEDE, COCINA, MOZO) son solo internos: a la persona se le muestra siempre el nombre legible.
 */
export const ROLES_PERSONAL = ["ADMIN_SEDE", "COCINA", "MOZO"];

export const ETIQUETAS_ROL = { ADMIN_SEDE: "Administrador de sede", COCINA: "Cocina", MOZO: "Mozo" };
export const ETIQUETAS_ROL_PLURAL = { ADMIN_SEDE: "Administradores de sede", COCINA: "Cocina", MOZO: "Mozos" };

export const etiquetaRol = (rol) => ETIQUETAS_ROL[rol] || "Sin rol";

export const PESTANAS_ESTADO = [
  { id: "activas", etiqueta: "Activas" },
  { id: "inactivas", etiqueta: "Inactivas" },
  { id: "todas", etiqueta: "Todas" },
];

/** «09/11/2026, 9:05 p. m.» en hora de Lima, o «Nunca» si la cuenta jamás inició sesión. */
export const ultimoAcceso = (valor) => formatearFechaHora12(valor) || "Nunca";

/** Fecha de creación «dd/mm/aaaa» (la hora no importa). */
export const fechaCreacion = (valor) => (formatearFechaHora12(valor) || "").split(",")[0];

export function nombreDeSede(sedes, sedeId) {
  return (sedes || []).find((s) => s.id === sedeId)?.nombre || "Sin sede";
}

/** Solo cuentas de personal (el listado del servidor trae también clientes y Súper Admin). */
export const soloPersonal = (usuarios) => (Array.isArray(usuarios) ? usuarios : []).filter((u) => ROLES_PERSONAL.includes(u.rol));

/** Tarjetas de arriba: cuentas activas en total y por rol. */
export function resumirCuentas(cuentas) {
  const activas = (cuentas || []).filter((c) => c.activo);
  return {
    total: activas.length,
    ADMIN_SEDE: activas.filter((c) => c.rol === "ADMIN_SEDE").length,
    COCINA: activas.filter((c) => c.rol === "COCINA").length,
    MOZO: activas.filter((c) => c.rol === "MOZO").length,
  };
}

export function contarPorEstado(cuentas) {
  const lista = cuentas || [];
  const activas = lista.filter((c) => c.activo).length;
  return { activas, inactivas: lista.length - activas, todas: lista.length };
}

export const FILTROS_CUENTAS_VACIOS = { busqueda: "", rol: "", sedeId: "", estado: "activas" };

/** ¿Hay algún filtro distinto del estado de fábrica (sin contar la pestaña)? */
export const hayFiltrosDeCuentas = ({ busqueda, rol, sedeId }) => Boolean(normalizarTexto(busqueda) || rol || sedeId);

/** Búsqueda por nombre o correo (sin tildes ni mayúsculas), rol, sede y pestaña de estado. */
export function filtrarCuentas(cuentas, { busqueda = "", rol = "", sedeId = "", estado = "activas" } = {}) {
  const texto = normalizarTexto(busqueda);
  return (cuentas || []).filter((c) => {
    if (estado === "activas" && !c.activo) return false;
    if (estado === "inactivas" && c.activo) return false;
    if (rol && c.rol !== rol) return false;
    if (sedeId !== "" && sedeId != null && Number(c.sede_id) !== Number(sedeId)) return false;
    return !texto || normalizarTexto(c.nombre).includes(texto) || normalizarTexto(c.email).includes(texto);
  });
}

/** Mensaje de vacío según lo que esté filtrado. */
export function mensajeVacioCuentas({ total, filtros }) {
  if (total === 0) return "Todavía no hay cuentas de personal.";
  if (hayFiltrosDeCuentas(filtros)) return "Ninguna cuenta coincide con la búsqueda o los filtros.";
  if (filtros.estado === "inactivas") return "No hay cuentas inactivas.";
  return "No hay cuentas activas.";
}

/** Valores iniciales del formulario: la cuenta al editar (celular con su máscara) o una cuenta nueva en blanco. */
export function valoresFormularioCuenta(modo, cuenta, sedesActivas = []) {
  if (modo === "editar") return { nombre: cuenta.nombre, email: cuenta.email, telefono: formatearTelefono(cuenta.telefono) };
  return { nombre: "", email: "", telefono: "", password: "", rol: "ADMIN_SEDE", sede_id: sedesActivas[0]?.id ?? "" };
}

/** Reglas de la contraseña, visibles mientras se escribe (espejo del servidor: 8 a 128 caracteres). */
export function reglasPassword(valor = "") {
  return [{ id: "largo", texto: "Entre 8 y 128 caracteres", cumple: valor.length >= 8 && valor.length <= 128 }];
}

/**
 * Lee el aviso estructurado del servidor ({error, codigo, detalle}).
 * `requiereConfirmacion` es true cuando el servidor pide confirmar que la sede quedará sin administrador.
 */
export function avisoDelServidor(error) {
  const datos = error?.response?.data || {};
  return {
    estado: error?.response?.status,
    codigo: datos.codigo || null,
    mensaje: typeof datos.error === "string" ? datos.error : "",
    campo: datos.campo || null,
    detalle: datos.detalle || null,
    requiereConfirmacion: datos.codigo === "SEDE_SIN_ADMIN",
    trabajoEnCurso: datos.codigo === "TRABAJO_EN_CURSO",
  };
}
