import { normalizarTexto } from "@/utils/busqueda";
import { componentesLima, formatearFechaLima } from "@/utils/fechaHora";

/**
 * Parámetros del sistema (Súper Admin): lógica pura de presentación y validación.
 * El servidor trae los metadatos (grupo, nombre, descripción, unidad, mínimo, máximo, valor por defecto); aquí solo se
 * formatea, se agrupa, se busca y se valida igual que lo hace el servidor (que siempre tiene la última palabra).
 */
export const GRUPOS_PARAMETROS = [
  { id: "Pedidos", icono: "pedidos", descripcion: "Tiempos estimados, avisos de demora y costo del delivery de los pedidos." },
  { id: "Pagos", icono: "pagos", descripcion: "Cuánto espera un pedido su pago y cada cuánto se revisan los pagos sin respuesta." },
  { id: "Reservas", icono: "reservas", descripcion: "Duración, anticipación, tolerancia y cancelación de las reservas de mesa." },
  { id: "Lista de espera", icono: "espera", descripcion: "Cuánto tiempo se retiene una mesa liberada y cuántas solicitudes puede tener una persona." },
  { id: "Fidelización", icono: "fidelizacion", descripcion: "Puntos, niveles y multiplicadores del programa de fidelización." },
  { id: "Otros", icono: "otros", descripcion: "Otros valores de configuración del sistema." },
];

const UNIDADES = {
  minutos: ["minuto", "minutos"],
  horas: ["hora", "horas"],
  solicitudes: ["solicitud", "solicitudes"],
  puntos: ["punto", "puntos"],
  veces: ["vez", "veces"],
  personas: ["persona", "personas"],
};

/** Número sin ceros sobrantes: «1.50» → «1.5», «15» → «15». */
const numeroLimpio = (valor) => String(Number(String(valor).replace(",", ".")));

/** Valor con su unidad, en singular o plural: «S/ 5.00», «1 punto», «3 solicitudes», «1.5 veces». */
export function formatearValorParametro(parametro, valor = parametro.valor) {
  if (parametro.tipo === "soles") return `S/ ${Number(String(valor).replace(",", ".")).toFixed(2)}`;
  if (parametro.tipo === "texto" || !parametro.unidad) return String(valor);
  const [singular, plural] = UNIDADES[parametro.unidad] || [parametro.unidad, parametro.unidad];
  const numero = numeroLimpio(valor);
  return `${numero} ${Number(numero) === 1 ? singular : plural}`;
}

/** «1 a 120 minutos» / «S/ 0.00 a S/ 50.00»; vacío si el parámetro es de texto. */
export function rangoParametro(parametro) {
  if (parametro.minimo == null || parametro.maximo == null) return "";
  if (parametro.tipo === "soles") return `${formatearValorParametro(parametro, parametro.minimo)} a ${formatearValorParametro(parametro, parametro.maximo)}`;
  return `${numeroLimpio(parametro.minimo)} a ${formatearValorParametro(parametro, parametro.maximo)}`;
}

/** Sufijo del campo de edición («minutos», «soles», «veces»). */
export function sufijoParametro(parametro) {
  if (parametro.tipo === "soles") return "soles";
  return UNIDADES[parametro.unidad]?.[1] || parametro.unidad || "";
}

/** El campo acepta coma o punto decimal; el servidor recibe siempre punto. */
export const valorParaEnviar = (texto) => String(texto ?? "").trim().replace(",", ".");

/** Texto del valor por defecto tal como se escribe en el campo («5.00», «1.5», «15»). */
export const valorDefectoParaCampo = (parametro) => (parametro.valor_defecto == null ? "" : String(parametro.valor_defecto));

/** Mensaje de error del campo (en español) o cadena vacía si el valor es válido. */
export function validarValorParametro(parametro, texto) {
  const valor = valorParaEnviar(texto);
  if (!valor) return "Escribe un valor.";
  if (parametro.tipo === "texto") return valor.length > 100 ? "El valor no puede superar 100 caracteres." : "";
  const rango = rangoParametro(parametro);
  const patron = /^\d+(\.\d+)?$/;
  if (parametro.tipo === "entero") {
    if (!patron.test(valor) || !Number.isInteger(Number(valor))) return `Ingresa un número entero entre ${rango.replace(" a ", " y ")}.`;
  } else if (!patron.test(valor) || !/^\d+(\.\d{1,2})?$/.test(valor)) {
    return parametro.tipo === "soles"
      ? `Ingresa un monto en soles entre ${rango.replace(" a ", " y ")}, con hasta 2 decimales.`
      : `Ingresa un número entre ${rango.replace(" a ", " y ")}, con hasta 2 decimales.`;
  }
  const numero = Number(valor);
  if (numero < Number(parametro.minimo) || numero > Number(parametro.maximo)) {
    return `El valor debe estar entre ${rango.replace(" a ", " y ")}.`;
  }
  return "";
}

/** Comparación numérica o de texto: ¿el valor escrito es el que ya tiene el parámetro? */
export function esMismoValor(parametro, texto) {
  const nuevo = valorParaEnviar(texto);
  if (parametro.tipo === "texto") return nuevo === String(parametro.valor);
  return Number(nuevo) === Number(parametro.valor);
}

/** «Antes» y «Después» para la confirmación, con el mismo formato que el resto de la pantalla. */
export function resumenCambio(parametro, texto) {
  const nuevo = valorParaEnviar(texto);
  const normalizado = parametro.tipo === "texto" ? nuevo : parametro.tipo === "soles" ? Number(nuevo).toFixed(2) : numeroLimpio(nuevo);
  return { antes: formatearValorParametro(parametro), despues: formatearValorParametro(parametro, normalizado) };
}

/** Búsqueda por nombre o descripción (sin tildes ni mayúsculas). */
export function filtrarParametros(parametros, busqueda) {
  const texto = normalizarTexto(busqueda);
  if (!texto) return parametros || [];
  return (parametros || []).filter((p) => normalizarTexto(p.nombre).includes(texto) || normalizarTexto(p.descripcion).includes(texto));
}

/** Secciones en el orden fijo de `GRUPOS_PARAMETROS`; solo las que tienen parámetros. Un grupo desconocido va a «Otros». */
export function agruparParametros(parametros) {
  const conocidos = new Set(GRUPOS_PARAMETROS.map((g) => g.id));
  const lista = (parametros || []).map((p) => (conocidos.has(p.grupo) ? p : { ...p, grupo: "Otros" }));
  return GRUPOS_PARAMETROS
    .map((grupo) => ({ ...grupo, parametros: lista.filter((p) => p.grupo === grupo.id) }))
    .filter((grupo) => grupo.parametros.length > 0);
}

export const parametroSoloLectura = (parametro) => parametro.grupo === "Fidelización" || Boolean(parametro.solo_lectura);

export function resumirParametros(parametros) {
  let editables = 0;
  let ultimaActualizacion = null;
  let ultimoInstante = -Infinity;

  for (const parametro of parametros) {
    if (!parametroSoloLectura(parametro)) editables++;
    const fecha = componentesLima(parametro.modificado_en);
    if (fecha?.anio == null || fecha.hora == null) continue;
    const instante = Date.UTC(fecha.anio, fecha.mes - 1, fecha.dia, fecha.hora, fecha.minuto, fecha.segundo);
    if (instante > ultimoInstante) {
      ultimoInstante = instante;
      ultimaActualizacion = parametro.modificado_en;
    }
  }

  return { total: parametros.length, editables, ultimaActualizacion };
}

/** «Modificado el 09/11/2026 por Ana» (o solo la fecha); vacío si nunca se modificó. */
export function textoModificado(parametro) {
  const fecha = formatearFechaLima(parametro.modificado_en);
  if (!fecha) return "";
  return `Modificado el ${fecha}${parametro.modificado_por ? ` por ${parametro.modificado_por}` : ""}`;
}

// ------------------------------------------------------------------ navegación por grupos, memoria de pestaña y columnas
export const PESTANA_DEFECTO = "Pedidos";
export const CLAVE_PESTANA = "parametros:pestana";
export const ANCHO_DOS_COLUMNAS = 1280;
export const MINIMO_PARA_DOS_COLUMNAS = 6;

/** Pestañas con su contador, en el orden fijo de los grupos; «Otros» solo si existe. */
export function pestanasDeGrupos(parametros) {
  return agruparParametros(parametros).map((g) => ({ id: g.id, cantidad: g.parametros.length }));
}

/** La pestaña elegida si existe; si no, Pedidos; y si tampoco, la primera disponible. */
export function resolverPestana(elegida, pestanas) {
  const ids = pestanas.map((p) => p.id);
  if (ids.includes(elegida)) return elegida;
  return ids.includes(PESTANA_DEFECTO) ? PESTANA_DEFECTO : ids[0] || PESTANA_DEFECTO;
}

/** Una columna, o dos cuando la pantalla es ancha (≥ 1280 px) y el grupo tiene 6 parámetros o más. */
export function columnasDeGrupo(cantidad, ancho) {
  return ancho >= ANCHO_DOS_COLUMNAS && cantidad >= MINIMO_PARA_DOS_COLUMNAS ? 2 : 1;
}

/** sessionStorage si está disponible (puede faltar o lanzar en ventanas privadas); si no, null. */
export function almacenSesion() {
  try {
    return typeof window !== "undefined" && window.sessionStorage ? window.sessionStorage : null;
  } catch {
    return null;
  }
}

export function leerPestanaGuardada(almacen = almacenSesion()) {
  try {
    return almacen?.getItem(CLAVE_PESTANA) || null;
  } catch {
    return null;
  }
}

export function guardarPestana(id, almacen = almacenSesion()) {
  try {
    if (!almacen) return false;
    almacen.setItem(CLAVE_PESTANA, id);
    return true;
  } catch {
    return false;
  }
}

/** Parte un texto en tramos para resaltar la búsqueda (sin distinguir tildes ni mayúsculas): [{texto, coincide}]. */
export function resaltarCoincidencias(texto, busqueda) {
  const original = String(texto ?? "");
  const aguja = normalizarTexto(busqueda);
  if (!aguja) return [{ texto: original, coincide: false }];
  let normalizado = "";
  const origen = [];
  [...original].forEach((caracter, i) => {
    const n = caracter.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
    for (const _ of n) origen.push(i);
    normalizado += n;
  });
  const caracteres = [...original];
  const tramos = [];
  let desde = 0;
  let cursor = 0;
  while (cursor <= normalizado.length - aguja.length) {
    const pos = normalizado.indexOf(aguja, cursor);
    if (pos === -1) break;
    const ini = origen[pos];
    const fin = origen[pos + aguja.length - 1] + 1;
    if (ini > desde) tramos.push({ texto: caracteres.slice(desde, ini).join(""), coincide: false });
    tramos.push({ texto: caracteres.slice(ini, fin).join(""), coincide: true });
    desde = fin;
    cursor = pos + aguja.length;
  }
  if (desde < caracteres.length) tramos.push({ texto: caracteres.slice(desde).join(""), coincide: false });
  return tramos.length ? tramos : [{ texto: original, coincide: false }];
}

export const textoResultados = (n) => `${n} ${n === 1 ? "resultado" : "resultados"}`;
