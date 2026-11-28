import { normalizarTexto } from "@/utils/busqueda";
import { formatearFechaLima } from "@/utils/fechaHora";
import { etiquetaRol } from "@/utils/cuentas";

/**
 * Auditoría del Súper Admin: lenguaje legible (acciones, recursos, campos), diferencias antes/después, agrupación del
 * selector de usuario y validación de fechas. Funciones puras: no cambian lo que guarda el servidor, solo cómo se lee.
 */

// ------------------------------------------------------------------ acciones
export const ACCIONES_AUDITORIA = {
  CREAR: { texto: "Creó", clase: "bg-brand-success/15 text-brand-ink border-brand-success" },
  EDITAR: { texto: "Editó", clase: "bg-brand-gold/40 text-brand-ink border-brand-gold" },
  ELIMINAR: { texto: "Eliminó", clase: "bg-brand-error/10 text-brand-ink border-brand-error" },
  LOGIN: { texto: "Inició sesión", clase: "bg-brand-cream text-brand-ink border-brand-line" },
  EXPORTAR: { texto: "Exportó", clase: "bg-brand-cream text-brand-ink border-brand-line" },
  REEMBOLSAR: { texto: "Reembolsó", clase: "bg-brand-gold/40 text-brand-ink border-brand-gold" },
  CAMBIAR_ESTADO: { texto: "Cambió el estado", clase: "bg-brand-gold/40 text-brand-ink border-brand-gold" },
};
const ACCION_DESCONOCIDA = { texto: "Realizó una acción", clase: "bg-brand-cream text-brand-ink border-brand-line" };

export const accionAuditoria = (codigo) => ACCIONES_AUDITORIA[codigo] || ACCION_DESCONOCIDA;
export const opcionesAcciones = () => Object.entries(ACCIONES_AUDITORIA).map(([valor, { texto }]) => ({ valor, texto }));

// ------------------------------------------------------------------ recursos (entidades)
// «usuarios» son las cuentas de personal y clientes (Cuenta); «cuentas» son las cuentas de mesa (cobro en salón):
// se mantienen distintas para no confundir a quien audita.
export const ENTIDADES_AUDITORIA = {
  usuarios: "Cuenta",
  cuentas: "Cuenta de mesa",
  productos: "Producto",
  recomendaciones_dia: "Recomendación del día",
  categorias: "Categoría",
  sedes: "Sede",
  parametros: "Parámetro",
  pedidos: "Pedido",
  pagos: "Pago",
  insumos: "Insumo",
  recetas: "Receta",
  inventario: "Inventario",
  mesa: "Mesa",
  catalogo_cupones: "Cupón del catálogo",
  fidelizacion_niveles: "Niveles de fidelización",
  reportes: "Reportes",
};

const humanizar = (clave) => {
  const texto = String(clave ?? "").replaceAll("_", " ").trim();
  return texto ? texto.charAt(0).toUpperCase() + texto.slice(1) : "Otro";
};

export const entidadAuditoria = (clave) => ENTIDADES_AUDITORIA[clave] || humanizar(clave);

export const opcionesEntidades = () =>
  Object.entries(ENTIDADES_AUDITORIA).map(([valor, texto]) => ({ valor, texto })).sort((a, b) => a.texto.localeCompare(b.texto, "es"));

/** Nombre del recurso sacado del detalle (nombre, correo o clave); null si no hay. */
export function nombreRecurso(fila) {
  const datos = fila.datos_despues || fila.datos_antes || {};
  if (fila.entidad === "parametros") return datos.clave || null;
  return datos.nombre || datos.email || datos.clave || null;
}

/** «Cuenta: Admin Sede 1», «Parámetro: costo_delivery_fijo» o solo «Inventario» (sin números de id). */
export function recursoLegible(fila) {
  const tipo = entidadAuditoria(fila.entidad);
  const nombre = nombreRecurso(fila);
  return nombre ? `${tipo}: ${nombre}` : tipo;
}

export function filtrarEventosPagina(items, consulta) {
  const texto = normalizarTexto(consulta);
  if (!texto) return items;
  return items.filter((fila) => (
    [fila.usuario?.nombre, fila.usuario?.email, recursoLegible(fila)].some((valor) => normalizarTexto(valor).includes(texto))
  ));
}

// ------------------------------------------------------------------ campos y valores
const CAMPOS_ES = {
  id: "Identificador", nombre: "Nombre", email: "Correo", telefono: "Teléfono", rol: "Rol", sede_id: "Sede", activo: "Activo",
  activa: "Activa", clave: "Clave del parámetro", valor: "Valor", descripcion: "Descripción", precio: "Precio",
  imagen_url: "Imagen", categoria_id: "Categoría", agotado_manual: "Agotado a mano", agotado_auto: "Agotado automático",
  etiquetas: "Etiquetas", producto_id: "Producto", fecha: "Fecha", orden: "Orden", productos_movidos: "Productos movidos",
  movidos_a: "Movidos a", direccion: "Dirección", hora_apertura: "Hora de apertura", hora_cierre: "Hora de cierre",
  portada_url: "Portada", portadas: "Portadas", estado: "Estado", entregado_at: "Entregado", monto: "Monto", pedido_id: "Pedido",
  motivo: "Motivo", estado_pedido_previo: "Estado previo del pedido", reembolso_id: "Reembolso", manual: "Manual",
  pedido_cancelado: "Pedido cancelado", unidad: "Unidad", stock_actual: "Stock actual", stock_minimo: "Stock mínimo",
  categoria: "Categoría", ingredientes: "Ingredientes", fecha_desde: "Desde", fecha_hasta: "Hasta", formato: "Formato",
  insumo_id: "Insumo", tipo: "Tipo", incluir_desactivados: "Incluye desactivados", modo: "Modo", metodo: "Método de pago",
  total: "Total", mesa_id: "Mesa", reserva_id: "Reserva", aviso_reserva_confirmado: "Aviso de reserva confirmado",
  numero: "Número", capacidad: "Capacidad", tipo_ocasion: "Ocasión", puntos_requeridos: "Puntos requeridos",
  tipo_descuento: "Tipo de descuento", monto_minimo_pedido: "Monto mínimo del pedido", vigencia_dias: "Vigencia (días)",
  nivel_minimo: "Nivel mínimo", puntos_por_sol: "Puntos por sol", nivel_plata_min: "Puntos para Plata", nivel_oro_min: "Puntos para Oro",
  multiplicador_plata: "Multiplicador Plata", multiplicador_oro: "Multiplicador Oro", sesiones_cerradas: "Sesiones cerradas",
  restablecimiento: "Restablecimiento de contraseña", cuentas_cambiadas_de_nivel: "Cuentas que cambiaron de nivel",
};
export const campoLegible = (campo) => CAMPOS_ES[campo] || humanizar(campo);

const CAMPOS_DINERO = new Set(["precio", "monto", "total", "monto_minimo_pedido"]);
const RESTABLECIMIENTO = { enlace_enviado: "Enlace enviado al correo", correo_no_configurado: "No se envió: correo sin configurar" };

/** Texto de un valor para la tabla: Sí/No, nombre de la sede, rol legible, soles, listas; «—» si no hay valor. */
export function valorLegible(campo, valor, { sedes = [] } = {}) {
  if (valor === null || valor === undefined || valor === "") return "—";
  if (typeof valor === "boolean") return valor ? "Sí" : "No";
  if (campo === "sede_id" || campo === "movidos_a") {
    return sedes.find((s) => Number(s.id) === Number(valor))?.nombre || `Sede ${valor}`;
  }
  if (campo === "rol") return etiquetaRol(valor);
  if (campo === "restablecimiento") return RESTABLECIMIENTO[valor] || String(valor);
  if (CAMPOS_DINERO.has(campo) && !Number.isNaN(Number(valor))) return `S/ ${Number(valor).toFixed(2)}`;
  if (Array.isArray(valor)) return valor.length === 0 ? "—" : valor.map((v) => (typeof v === "object" ? JSON.stringify(v) : String(v))).join(", ");
  if (typeof valor === "object") return JSON.stringify(valor);
  if (campo?.startsWith("fecha") && /^\d{4}-\d{2}-\d{2}$/.test(String(valor))) return formatearFechaLima(valor);
  return String(valor);
}

const iguales = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/**
 * Compara antes y después. `cambios` son solo los campos que cambiaron (con etiqueta en español y valores legibles);
 * `sinCambios` quedan para «Ver datos completos». Con una sola cara (crear o eliminar) no hay comparación.
 */
export function diferencias(antes, despues, contexto = {}) {
  const a = antes || {};
  const d = despues || {};
  const campos = [...new Set([...Object.keys(d), ...Object.keys(a)])];
  const cambios = [];
  const sinCambios = [];
  for (const campo of campos) {
    const fila = {
      campo, etiqueta: campoLegible(campo), antes: valorLegible(campo, a[campo], contexto), despues: valorLegible(campo, d[campo], contexto),
    };
    (iguales(a[campo], d[campo]) ? sinCambios : cambios).push(fila);
  }
  return { cambios, sinCambios };
}

/** Disposición del detalle: comparar (editar), solo después (crear), solo antes (eliminar) o metadatos (login/exportar). */
export function tipoDetalle(fila) {
  if (fila.accion === "LOGIN" || fila.accion === "EXPORTAR") return "metadatos";
  if (fila.accion === "CREAR") return "crear";
  if (fila.accion === "ELIMINAR") return "eliminar";
  if (fila.datos_antes && fila.datos_despues) return "comparar";
  if (fila.datos_despues) return "crear";
  if (fila.datos_antes) return "eliminar";
  return "vacio";
}

/** Pares «Campo / Valor» de una sola cara (crear, eliminar, metadatos), sin el identificador interno. */
export function camposDe(datos, contexto = {}) {
  return Object.entries(datos || {})
    .filter(([campo]) => campo !== "id")
    .map(([campo, valor]) => ({ campo, etiqueta: campoLegible(campo), valor: valorLegible(campo, valor, contexto) }));
}

/** Línea de resumen bajo la acción: «Valor: 5 → 6», «Sede: A → B»; vacía si no hay nada claro que decir. */
export function resumenAuditoria(fila, contexto = {}) {
  if (tipoDetalle(fila) !== "comparar") return "";
  const { cambios } = diferencias(fila.datos_antes, fila.datos_despues, contexto);
  const visibles = cambios.filter((c) => c.campo !== "id");
  if (visibles.length === 0) return "";
  const texto = visibles.slice(0, 2).map((c) => `${c.etiqueta}: ${c.antes} → ${c.despues}`).join(" · ");
  return visibles.length > 2 ? `${texto} · y ${visibles.length - 2} más` : texto;
}

export const sedeDeFila = (fila) => fila.sede?.nombre ?? "Global";
export const textoEventos = (n) => `${n} ${n === 1 ? "evento" : "eventos"}`;

// ------------------------------------------------------------------ filtros
const ORDEN_PERSONAL = { SUPER_ADMIN: 0, ADMIN_SEDE: 1, COCINA: 2, MOZO: 3 };
const ROL_AUDITORIA = { SUPER_ADMIN: "Súper Admin", ADMIN_SEDE: "Administrador de sede", COCINA: "Cocina", MOZO: "Mozo" };
export const rolDeUsuario = (rol) => ROL_AUDITORIA[rol] || "Cliente";

/** Corta con elipsis: «Nombre muy largo · correo…». */
export const truncar = (texto, maximo = 56) => (texto.length > maximo ? `${texto.slice(0, maximo - 1).trimEnd()}…` : texto);

/** Grupos «Personal» (Súper Admin, Admins, Cocina, Mozos) y «Clientes», el personal primero; cada uno ordenado por nombre. */
export function agruparUsuarios(usuarios, busqueda = "") {
  const texto = normalizarTexto(busqueda);
  const coincide = (u) => !texto || normalizarTexto(u.nombre).includes(texto) || normalizarTexto(u.email).includes(texto);
  const porNombre = (a, b) => String(a.nombre).localeCompare(String(b.nombre), "es");
  const personal = (usuarios || []).filter((u) => u.rol in ORDEN_PERSONAL && coincide(u))
    .sort((a, b) => ORDEN_PERSONAL[a.rol] - ORDEN_PERSONAL[b.rol] || porNombre(a, b));
  const clientes = (usuarios || []).filter((u) => !(u.rol in ORDEN_PERSONAL) && coincide(u)).sort(porNombre);
  return [
    { id: "personal", titulo: "Personal", usuarios: personal },
    { id: "clientes", titulo: "Clientes", usuarios: clientes },
  ].filter((g) => g.usuarios.length > 0);
}

/** «Nombre · correo» cortado con elipsis (el texto completo va en `title`). */
export const etiquetaUsuario = (u) => `${u.nombre} · ${u.email}`;

/** Mensaje si «Desde» es posterior a «Hasta»; cadena vacía si las fechas son coherentes o falta alguna. */
export function validarRangoFechas(desde, hasta) {
  if (desde && hasta && desde > hasta) return "La fecha «Desde» no puede ser posterior a «Hasta». Corrige el rango.";
  return "";
}

export const FILTROS_AUDITORIA_VACIOS = { usuario_id: "", sede_id: "", entidad: "", accion: "", fecha_desde: "", fecha_hasta: "" };

/** Chips de los filtros aplicados: [{clave, texto}] con nombres legibles. */
export function chipsDeFiltros(consulta, { usuarios = [], sedes = [] } = {}) {
  const chips = [];
  const usuario = usuarios.find((u) => String(u.id) === String(consulta.usuario_id));
  if (consulta.usuario_id) chips.push({ clave: "usuario_id", texto: `Usuario: ${usuario ? usuario.nombre : `#${consulta.usuario_id}`}` });
  const sede = sedes.find((s) => String(s.id) === String(consulta.sede_id));
  if (consulta.sede_id) chips.push({ clave: "sede_id", texto: `Sede: ${sede ? sede.nombre : `#${consulta.sede_id}`}` });
  if (consulta.entidad) chips.push({ clave: "entidad", texto: `Entidad: ${entidadAuditoria(consulta.entidad)}` });
  if (consulta.accion) chips.push({ clave: "accion", texto: `Acción: ${accionAuditoria(consulta.accion).texto}` });
  if (consulta.fecha_desde) chips.push({ clave: "fecha_desde", texto: `Desde: ${formatearFechaLima(consulta.fecha_desde)}` });
  if (consulta.fecha_hasta) chips.push({ clave: "fecha_hasta", texto: `Hasta: ${formatearFechaLima(consulta.fecha_hasta)}` });
  return chips;
}
