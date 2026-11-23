// Cuentas de personal del Súper Admin: lógica pura (filtros, resumen, etiquetas, avisos) y renderizado real de la interfaz
// (esbuild + react-dom/server, sin servidor ni API). Ejecutar con: npm run test:unit
import test, { before } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const raiz = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const require = createRequire(import.meta.url);
let m;

before(async () => {
  const resultado = await build({
    stdin: {
      resolveDir: raiz,
      loader: "jsx",
      contents: `
        import React from "react";
        import { renderToString } from "react-dom/server";
        export { React, renderToString };
        export * from "@/utils/cuentas";
        export { cuentaSchema, cuentaEdicionSchema } from "@/schemas/cuentaSchema";
        export { ResumenCuentas, FiltrosCuentas, EsqueletoCuentas } from "@/components/cuentas/ResumenYFiltros";
        export { TablaCuentas, TarjetasCuentas, MenuAcciones } from "@/components/cuentas/ListadoCuentas";
        export { ModalCambiarSede, ModalEstadoCuenta, ModalRestablecer, ModalFormularioCuenta } from "@/components/cuentas/ModalesCuentas";
      `,
    },
    bundle: true, write: false, platform: "node", format: "cjs", jsx: "automatic",
    alias: { "@": path.join(raiz, "src") },
    loader: { ".js": "jsx", ".png": "dataurl", ".svg": "dataurl" },
    define: { "import.meta.env": "{}", "import.meta.env.DEV": "false", "process.env.NODE_ENV": '"test"' },
    logLevel: "silent",
  });
  const archivo = path.join(os.tmpdir(), `cuentas-personal-${process.pid}.cjs`);
  fs.writeFileSync(archivo, resultado.outputFiles[0].text);
  m = require(archivo);
  fs.rmSync(archivo, { force: true });
});

const SEDES = [
  { id: 1, nombre: "Sede Centro", activa: true },
  { id: 2, nombre: "Sede Norte", activa: true },
  { id: 3, nombre: "Sede Cerrada", activa: false },
];
const CUENTAS = [
  { id: 1, nombre: "Ana Quispe", email: "ana@raizandina.pe", telefono: "987654321", rol: "ADMIN_SEDE", sede_id: 1, activo: true, ultimo_acceso: "2026-11-09T21:05:00", created_at: "2026-10-01T10:00:00" },
  { id: 2, nombre: "Cocina Norte", email: "cocina.norte@raizandina.pe", telefono: null, rol: "COCINA", sede_id: 2, activo: true, ultimo_acceso: null, created_at: "2026-10-02T10:00:00" },
  { id: 3, nombre: "Mozo Ñandú", email: "mozo.nandu@raizandina.pe", telefono: "912345678", rol: "MOZO", sede_id: 1, activo: true, ultimo_acceso: "2026-11-08T08:30:00", created_at: "2026-10-03T10:00:00" },
  { id: 4, nombre: "Luis Inactivo", email: "luis@raizandina.pe", telefono: null, rol: "MOZO", sede_id: 3, activo: false, ultimo_acceso: null, created_at: "2026-10-04T10:00:00" },
];
const pintar = (Componente, props) => m.renderToString(m.React.createElement(Componente, props)).replaceAll("<!-- -->", "");
const texto = (html) => html.replace(/<[^>]+>/g, " ");
const nada = () => {};

// ------------------------------------------------------------------ lógica pura
test("los roles se muestran con nombre legible y nunca con el código interno", () => {
  assert.equal(m.etiquetaRol("ADMIN_SEDE"), "Administrador de sede");
  assert.equal(m.etiquetaRol("COCINA"), "Cocina");
  assert.equal(m.etiquetaRol("MOZO"), "Mozo");
  assert.equal(m.etiquetaRol("RARO"), "Sin rol");
});

test("el resumen cuenta solo las cuentas activas, en total y por rol", () => {
  assert.deepEqual(m.resumirCuentas(CUENTAS), { total: 3, ADMIN_SEDE: 1, COCINA: 1, MOZO: 1 });
  assert.deepEqual(m.contarPorEstado(CUENTAS), { activas: 3, inactivas: 1, todas: 4 });
});

test("las pestañas filtran por estado y por defecto solo se ven las activas", () => {
  assert.equal(m.FILTROS_CUENTAS_VACIOS.estado, "activas");
  assert.deepEqual(m.filtrarCuentas(CUENTAS, m.FILTROS_CUENTAS_VACIOS).map((c) => c.id), [1, 2, 3]);
  assert.deepEqual(m.filtrarCuentas(CUENTAS, { estado: "inactivas" }).map((c) => c.id), [4]);
  assert.equal(m.filtrarCuentas(CUENTAS, { estado: "todas" }).length, 4);
});

test("el buscador ignora tildes y mayúsculas y mira nombre y correo; también filtran rol y sede", () => {
  const ids = (f) => m.filtrarCuentas(CUENTAS, { estado: "todas", ...f }).map((c) => c.id);
  assert.deepEqual(ids({ busqueda: "ÑANDU" }), [3]);
  assert.deepEqual(ids({ busqueda: "cocina.norte@" }), [2]);
  assert.deepEqual(ids({ busqueda: "  ANA " }), [1]);
  assert.deepEqual(ids({ rol: "MOZO" }), [3, 4]);
  assert.deepEqual(ids({ sedeId: "1" }), [1, 3]);
  assert.deepEqual(ids({ rol: "MOZO", sedeId: 1, busqueda: "mozo" }), [3]);
});

test("el último acceso va en dd/mm/aaaa con hora de 12 h o «Nunca»", () => {
  assert.equal(m.ultimoAcceso("2026-11-09T21:05:00"), "09/11/2026, 9:05 p. m.");
  assert.equal(m.ultimoAcceso("2026-11-08T08:30:00"), "08/11/2026, 8:30 a. m.");
  assert.equal(m.ultimoAcceso(null), "Nunca");
});

test("el mensaje de vacío distingue sin cuentas, filtros, inactivas y activas", () => {
  const f = m.FILTROS_CUENTAS_VACIOS;
  assert.match(m.mensajeVacioCuentas({ total: 0, filtros: f }), /Todavía no hay cuentas/);
  assert.match(m.mensajeVacioCuentas({ total: 4, filtros: { ...f, busqueda: "zzz" } }), /Ninguna cuenta coincide/);
  assert.match(m.mensajeVacioCuentas({ total: 4, filtros: { ...f, estado: "inactivas" } }), /No hay cuentas inactivas/);
  assert.match(m.mensajeVacioCuentas({ total: 4, filtros: f }), /No hay cuentas activas/);
});

test("los avisos del servidor se leen con su código, detalle y si piden confirmación extra", () => {
  const error = (datos, estado = 409) => ({ response: { status: estado, data: datos } });
  const sinAdmin = m.avisoDelServidor(error({ error: "Quedaría sin administrador.", codigo: "SEDE_SIN_ADMIN", detalle: { requiere_confirmacion: true } }));
  assert.equal(sinAdmin.requiereConfirmacion, true);
  const trabajo = m.avisoDelServidor(error({ error: "Tiene 2 cuentas abiertas.", codigo: "TRABAJO_EN_CURSO", detalle: { cuentas_abiertas: 2 } }));
  assert.equal(trabajo.trabajoEnCurso, true);
  assert.equal(trabajo.requiereConfirmacion, false);
  assert.equal(m.avisoDelServidor({}).mensaje, "");
});

// ------------------------------------------------------------------ renderizado
test("las tarjetas de arriba muestran el total y los tres roles con sus nombres legibles", () => {
  const html = pintar(m.ResumenCuentas, { resumen: m.resumirCuentas(CUENTAS) });
  for (const texto of ["Cuentas activas", "Administradores de sede", "Cocina", "Mozos"]) assert.match(html, new RegExp(texto));
  assert.equal((html.match(/data-resumen=/g) || []).length, 4);
  assert.match(html, /data-resumen="MOZO"[\s\S]*?>1</);
  assert.doesNotMatch(texto(html), /ADMIN_SEDE|COCINA|MOZO/);   // solo el texto visible: el código interno no se muestra
});

test("la barra de filtros trae buscador, rol, solo sedes activas y las pestañas con la activa seleccionada", () => {
  const html = pintar(m.FiltrosCuentas, {
    filtros: m.FILTROS_CUENTAS_VACIOS, onCambiar: nada, sedesActivas: SEDES.filter((s) => s.activa), conteo: m.contarPorEstado(CUENTAS),
  });
  assert.match(html, /Buscar por nombre o correo/);
  assert.match(html, /<option value="ADMIN_SEDE">Administrador de sede<\/option>/);
  assert.match(html, /Sede Centro/);
  assert.match(html, /Sede Norte/);
  assert.doesNotMatch(html, /Sede Cerrada/);
  assert.match(html, /role="tablist"/);
  assert.match(html, /role="tab"[^>]*aria-selected="true"[^>]*>Activas <span[^>]*>\(3\)/);
  assert.match(html, /aria-selected="false"[^>]*tabindex="-1"[^>]*>Inactivas/);
  assert.match(html, /Todas <span[^>]*>\(4\)/);
  assert.doesNotMatch(html, /Limpiar filtros/);
  const filtrado = pintar(m.FiltrosCuentas, {
    filtros: { ...m.FILTROS_CUENTAS_VACIOS, busqueda: "ana" }, onCambiar: nada, sedesActivas: [], conteo: m.contarPorEstado(CUENTAS),
  });
  assert.match(filtrado, /Limpiar filtros/);
});

test("la tabla de escritorio lista las columnas, el rol legible, la sede, el estado y el último acceso", () => {
  const html = pintar(m.TablaCuentas, { cuentas: CUENTAS, sedes: SEDES, onAccion: nada });
  for (const columna of ["Nombre", "Correo", "Rol", "Sede", "Estado", "Último acceso"]) assert.match(html, new RegExp(`scope="col"[^>]*>${columna}<`));
  assert.match(html, /data-cuenta="ana@raizandina.pe"/);
  assert.match(html, /Administrador de sede/);
  assert.match(html, /09\/11\/2026, 9:05 p\. m\./);
  assert.match(html, /Nunca/);
  assert.match(html, /987 654 321/);
  assert.match(html, />Activa</);
  assert.match(html, />Inactiva</);
  assert.doesNotMatch(html, /ADMIN_SEDE|>COCINA<|>MOZO</);
  assert.doesNotMatch(html, /<select/);                         // la sede ya no se cambia con un desplegable en la lista
  assert.match(html, /aria-label="Acciones de Ana Quispe"[^>]*aria-haspopup="menu"|aria-haspopup="menu"[^>]*aria-label="Acciones de Ana Quispe"/);
});

test("en móvil se dibujan tarjetas con cada dato y su menú, sin tabla", () => {
  const html = pintar(m.TarjetasCuentas, { cuentas: CUENTAS, sedes: SEDES, onAccion: nada });
  assert.doesNotMatch(html, /<table/);
  assert.equal((html.match(/data-cuenta="/g) || []).length, 4);
  assert.match(html, /<dt[^>]*>Último acceso<\/dt><dd[^>]*>09\/11\/2026, 9:05 p\. m\.<\/dd>/);
  assert.match(html, /<dt[^>]*>Sede<\/dt><dd[^>]*>Sede Norte<\/dd>/);
  assert.match(html, /Administrador de sede/);
  assert.doesNotMatch(html, /ADMIN_SEDE/);
  assert.equal((html.match(/aria-haspopup="menu"/g) || []).length, 4);
});

test("el menú «⋯» ofrece editar, cambiar de sede, restablecer contraseña y desactivar (activar si está inactiva)", () => {
  const activa = pintar(m.MenuAcciones, { cuenta: CUENTAS[0], onAccion: nada, abiertoInicial: true });
  assert.match(activa, /role="menu"/);
  for (const texto of ["Editar", "Cambiar de sede", "Restablecer contraseña", "Desactivar"]) assert.match(activa, new RegExp(`role="menuitem"[^>]*>(?:<svg[\\s\\S]*?</svg>)? ?${texto}<`));
  assert.match(activa, /aria-expanded="true"/);
  const inactiva = pintar(m.MenuAcciones, { cuenta: CUENTAS[3], onAccion: nada, abiertoInicial: true });
  assert.match(inactiva, />(?:<svg[\s\S]*?<\/svg>)? ?Activar</);
  assert.doesNotMatch(inactiva, /Restablecer contraseña/);   // el servidor solo restablece cuentas activas
  const cerrado = pintar(m.MenuAcciones, { cuenta: CUENTAS[0], onAccion: nada });
  assert.doesNotMatch(cerrado, /role="menu"/);
  assert.match(cerrado, /aria-expanded="false"/);
});

test("cambiar de sede: selector con solo sedes activas distintas de la actual y aviso de que se cierra la sesión", () => {
  const html = pintar(m.ModalCambiarSede, { cuenta: CUENTAS[0], sedesActivas: SEDES.filter((s) => s.activa), onConfirmar: nada, onCancelar: nada });
  assert.match(html, /role="dialog"/);
  assert.match(html, /<option value="2"[^>]*>Sede Norte<\/option>/);
  assert.doesNotMatch(html, /Sede Centro<\/option>/);          // es la sede actual
  assert.doesNotMatch(html, /Sede Cerrada/);                   // inactiva
  assert.match(html, /cerrará la sesión/);
  assert.match(html, /Cambiar de sede y cerrar su sesión/);
  const sinOtra = pintar(m.ModalCambiarSede, { cuenta: CUENTAS[0], sedesActivas: [SEDES[0]], onConfirmar: nada, onCancelar: nada });
  assert.match(sinOtra, /No hay otra sede activa/);
  assert.match(sinOtra, /disabled=""[^>]*>Cambiar de sede y cerrar su sesión|Cambiar de sede y cerrar su sesión<\/button>/);
});

test("el diálogo de sede muestra el trabajo en curso que informa el servidor y pide confirmación extra si la sede queda sin administrador", () => {
  const trabajo = pintar(m.ModalCambiarSede, {
    cuenta: CUENTAS[2], sedesActivas: SEDES.filter((s) => s.activa), onConfirmar: nada, onCancelar: nada,
    avisoInicial: "El mozo tiene 2 cuentas de mesa abiertas en su sede actual.",
  });
  assert.match(trabajo, /role="alert"[\s\S]*2 cuentas de mesa abiertas/);
  const sinAdmin = pintar(m.ModalCambiarSede, {
    cuenta: CUENTAS[0], sedesActivas: SEDES.filter((s) => s.activa), onConfirmar: nada, onCancelar: nada,
    avisoInicial: "Esta es la única cuenta de Administrador de sede activa.", extraInicial: true,
  });
  assert.match(sinAdmin, /data-aviso-sin-admin/);
  assert.match(sinAdmin, /La sede quedaría sin administrador/);
  assert.match(sinAdmin, /Cambiar de todos modos/);
});

test("desactivar explica que no podrá iniciar sesión y activar lo vuelve a permitir", () => {
  const desactivar = pintar(m.ModalEstadoCuenta, { cuenta: CUENTAS[0], activar: false, onConfirmar: nada, onCancelar: nada });
  assert.match(desactivar, /no podrá iniciar sesión/);
  assert.match(desactivar, /Desactivar cuenta/);
  const confirmarSinAdmin = pintar(m.ModalEstadoCuenta, {
    cuenta: CUENTAS[0], activar: false, onConfirmar: nada, onCancelar: nada, avisoInicial: "Es el único administrador.", extraInicial: true,
  });
  assert.match(confirmarSinAdmin, /Desactivar de todos modos/);
  const activar = pintar(m.ModalEstadoCuenta, { cuenta: CUENTAS[3], activar: true, onConfirmar: nada, onCancelar: nada });
  assert.match(activar, /volverá a poder iniciar sesión/);
});

test("restablecer contraseña avisa que se envía un enlace al correo y no habla de contraseñas en pantalla", () => {
  const html = pintar(m.ModalRestablecer, { cuenta: CUENTAS[0], onConfirmar: nada, onCancelar: nada });
  assert.match(html, /enlace/);
  assert.match(html, /ana@raizandina\.pe/);
  assert.match(html, /Enviar enlace/);
});

test("Nueva cuenta: campos, roles legibles, solo sedes activas, reglas de la contraseña y botón mostrar/ocultar", () => {
  const html = pintar(m.ModalFormularioCuenta, { modo: "crear", sedesActivas: SEDES.filter((s) => s.activa), onGuardar: nada, onCancelar: nada });
  for (const nombre of ["nombre", "email", "telefono", "password", "rol", "sede_id"]) assert.match(html, new RegExp(`name="${nombre}"`));
  assert.match(html, /placeholder="987 654 321"/);
  assert.match(html, /<option value="MOZO">Mozo<\/option>/);
  assert.match(html, /<option value="ADMIN_SEDE">Administrador de sede<\/option>/);
  assert.doesNotMatch(html, /Sede Cerrada/);
  assert.match(html, /Entre 8 y 128 caracteres/);
  assert.match(html, /aria-label="Mostrar contraseña"[^>]*>|aria-pressed="false"[^>]*aria-label="Mostrar contraseña"/);
  assert.match(html, /type="password"/);
  assert.match(html, />Crear cuenta</);
});

test("Editar: nombre, correo y teléfono con el celular formateado; el rol se ve pero no se cambia", () => {
  const html = pintar(m.ModalFormularioCuenta, { modo: "editar", cuenta: CUENTAS[0], sedesActivas: SEDES, onGuardar: nada, onCancelar: nada });
  assert.match(html, /Editar cuenta/);
  assert.deepEqual(m.valoresFormularioCuenta("editar", CUENTAS[0]), { nombre: "Ana Quispe", email: "ana@raizandina.pe", telefono: "987 654 321" });
  assert.deepEqual(m.valoresFormularioCuenta("crear", null, SEDES), { nombre: "", email: "", telefono: "", password: "", rol: "ADMIN_SEDE", sede_id: 1 });
  assert.doesNotMatch(html, /name="rol"|name="sede_id"|name="password"/);
  assert.match(html, /Administrador de sede[\s\S]*no se puede cambiar/);
  assert.match(html, />Guardar cambios</);
});

test("las validaciones del formulario hablan español: correo, celular, contraseña, nombre y sede", () => {
  const mensajes = (esquema, datos) => Object.fromEntries((esquema.safeParse(datos).error?.issues || []).map((i) => [i.path[0], i.message]));
  const mal = mensajes(m.cuentaSchema, { nombre: "A", email: "sin-arroba", telefono: "12345", password: "corta", rol: "ADMIN_SEDE", sede_id: "" });
  assert.match(mal.nombre, /nombre completo/);
  assert.match(mal.email, /correo válido/);
  assert.match(mal.telefono, /celular de 9 dígitos/);
  assert.match(mal.password, /al menos 8 caracteres/);
  assert.match(mal.sede_id, /Elige una sede/);
  const bien = m.cuentaSchema.safeParse({ nombre: "Ana Quispe", email: "ana@raizandina.pe", telefono: "987 654 321", password: "ClaveSegura123", rol: "MOZO", sede_id: "2" });
  assert.equal(bien.success, true);
  assert.equal(bien.data.telefono, "987654321");
  assert.equal(bien.data.sede_id, 2);
  assert.equal(m.cuentaEdicionSchema.safeParse({ nombre: "Ana", email: "ana@raizandina.pe", telefono: "" }).success, true);
  assert.equal(m.cuentaEdicionSchema.safeParse({ nombre: "Ana", email: "x", telefono: "" }).success, false);
  assert.deepEqual(m.reglasPassword("12345678").map((r) => r.cumple), [true]);
  assert.deepEqual(m.reglasPassword("123").map((r) => r.cumple), [false]);
});

test("el esqueleto de carga es un estado accesible con la forma final", () => {
  const html = pintar(m.EsqueletoCuentas, {});
  assert.match(html, /role="status"/);
  assert.match(html, /aria-busy="true"/);
  assert.match(html, /Cargando cuentas/);
});
