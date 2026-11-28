// Auditoría del Súper Admin en lenguaje legible: utilidades puras y renderizado real.
import assert from "node:assert/strict";
import React from "react";
import { renderToString } from "react-dom/server";
import { TablaAuditoria } from "@/components/auditoria/TablaAuditoria";
import { DetalleAuditoria } from "@/components/auditoria/DetalleAuditoria";
import { FiltrosAuditoria } from "@/components/auditoria/FiltrosAuditoria";
import { ComboUsuario } from "@/components/auditoria/ComboUsuario";
import {
  ENTIDADES_AUDITORIA, FILTROS_AUDITORIA_VACIOS, accionAuditoria, agruparUsuarios, chipsDeFiltros, diferencias, entidadAuditoria, filtrarEventosPagina, opcionesAcciones, opcionesEntidades, recursoLegible, resumenAuditoria, textoEventos, tipoDetalle, truncar, validarRangoFechas, valorLegible,
} from "@/utils/auditoria";

const SEDES = [{ id: 1, nombre: "Sede 1" }, { id: 2, nombre: "E2E Sede Inactiva" }];
const USUARIOS = [
  { id: 1, nombre: "Zoe Cliente", email: "zoe@mail.pe", rol: "CLIENTE" },
  { id: 2, nombre: "Mozo Uno", email: "mozo1@raizandina.pe", rol: "MOZO" },
  { id: 3, nombre: "Súper Admin", email: "superadmin@raizandina.pe", rol: "SUPER_ADMIN" },
  { id: 4, nombre: "Admin Sede 1", email: "admin.sede1@raizandina.pe", rol: "ADMIN_SEDE" },
  { id: 5, nombre: "Cocina Sede 1", email: "cocina.sede1@raizandina.pe", rol: "COCINA" },
  { id: 6, nombre: "Ana Cliente", email: "ana@mail.pe", rol: "CLIENTE" },
];
const fila = (extra) => ({
  id: 10, accion: "EDITAR", entidad: "usuarios", entidad_id: 2, created_at: "2026-11-09T21:05:33", ip: "127.0.0.1",
  usuario: { id: 3, nombre: "Súper Admin", email: "superadmin@raizandina.pe" }, sede: null, datos_antes: null, datos_despues: null, ...extra,
});
const EDICION_SEDE = fila({
  datos_antes: { id: 2, nombre: "Admin Sede 1", email: "a@x.pe", rol: "ADMIN_SEDE", sede_id: 2, activo: true },
  datos_despues: { id: 2, nombre: "Admin Sede 1", email: "a@x.pe", rol: "ADMIN_SEDE", sede_id: 1, activo: false },
});
const pintar = (Componente, props) => renderToString(React.createElement(Componente, props)).replaceAll("<!-- -->", "");
const texto = (html) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
const nada = () => {};

// ------------------------------------------------------------------ acciones y entidades
test("las acciones se muestran con etiqueta en español y las desconocidas con un texto legible", () => {
  const esperado = { CREAR: "Creó", EDITAR: "Editó", ELIMINAR: "Eliminó", LOGIN: "Inició sesión", EXPORTAR: "Exportó" };
  for (const [codigo, textoAccion] of Object.entries(esperado)) assert.equal(accionAuditoria(codigo).texto, textoAccion);
  assert.equal(accionAuditoria("INVENTADA").texto, "Realizó una acción");
  assert.ok(accionAuditoria("CREAR").clase.includes("success"));
  assert.deepEqual(opcionesAcciones().map((o) => o.valor).slice(0, 5), ["CREAR", "EDITAR", "ELIMINAR", "LOGIN", "EXPORTAR"]);
});

test("las entidades tienen etiqueta humana y el recurso lleva su nombre sin números de id", () => {
  assert.equal(entidadAuditoria("usuarios"), "Cuenta");
  assert.equal(entidadAuditoria("parametros"), "Parámetro");
  assert.equal(entidadAuditoria("sedes"), "Sede");
  assert.equal(entidadAuditoria("inventario"), "Inventario");
  assert.equal(entidadAuditoria("reportes"), "Reportes");
  assert.equal(entidadAuditoria("cuentas"), "Cuenta de mesa");
  assert.equal(entidadAuditoria("tabla_nueva"), "Tabla nueva");
  assert.equal(recursoLegible(EDICION_SEDE), "Cuenta: Admin Sede 1");
  assert.equal(recursoLegible(fila({ entidad: "parametros", datos_despues: { clave: "costo_delivery_fijo", valor: "6.00" } })), "Parámetro: costo_delivery_fijo");
  assert.equal(recursoLegible(fila({ entidad: "inventario", datos_despues: { formato: "xlsx" } })), "Inventario");
  assert.doesNotMatch(recursoLegible(fila({ entidad: "usuarios", entidad_id: 2 })), /#|\d/);
  assert.equal(opcionesEntidades().length, Object.keys(ENTIDADES_AUDITORIA).length);
});

// ------------------------------------------------------------------ diferencias
test("el detalle compara solo los campos que cambiaron, con nombres en español, sede por nombre y Sí/No", () => {
  const { cambios, sinCambios } = diferencias(EDICION_SEDE.datos_antes, EDICION_SEDE.datos_despues, { sedes: SEDES });
  assert.deepEqual(cambios.map((c) => [c.etiqueta, c.antes, c.despues]), [["Sede", "E2E Sede Inactiva", "Sede 1"], ["Activo", "Sí", "No"]]);
  assert.deepEqual(sinCambios.map((c) => c.campo).sort(), ["email", "id", "nombre", "rol"]);
  assert.equal(valorLegible("rol", "ADMIN_SEDE"), "Administrador de sede");
  assert.equal(valorLegible("sede_id", 99, { sedes: SEDES }), "Sede 99");
  assert.equal(valorLegible("precio", "12.5"), "S/ 12.50");
  assert.equal(valorLegible("nombre", null), "—");
});

test("el resumen bajo la acción dice qué cambió", () => {
  assert.equal(resumenAuditoria(EDICION_SEDE, { sedes: SEDES }), "Sede: E2E Sede Inactiva → Sede 1 · Activo: Sí → No");
  const parametro = fila({ entidad: "parametros", datos_antes: { id: 1, clave: "costo_delivery_fijo", valor: "5.00" }, datos_despues: { id: 1, clave: "costo_delivery_fijo", valor: "6.00" } });
  assert.equal(resumenAuditoria(parametro), "Valor: S/ 5.00 → S/ 6.00".replace("S/ 5.00 → S/ 6.00", "5.00 → 6.00"));
  assert.equal(resumenAuditoria(fila({ accion: "CREAR", datos_despues: { nombre: "X" } })), "");
  const muchos = fila({ datos_antes: { a: 1, b: 1, c: 1 }, datos_despues: { a: 2, b: 2, c: 2 } });
  assert.match(resumenAuditoria(muchos), /y 1 más$/);
});

test("cada tipo de evento elige su disposición: comparar, crear, eliminar o metadatos", () => {
  assert.equal(tipoDetalle(EDICION_SEDE), "comparar");
  assert.equal(tipoDetalle(fila({ accion: "CREAR", datos_despues: { nombre: "X" } })), "crear");
  assert.equal(tipoDetalle(fila({ accion: "ELIMINAR", datos_antes: { nombre: "X" } })), "eliminar");
  assert.equal(tipoDetalle(fila({ accion: "LOGIN" })), "metadatos");
  assert.equal(tipoDetalle(fila({ accion: "EXPORTAR", entidad: "reportes", datos_despues: { formato: "pdf" } })), "metadatos");
  assert.equal(tipoDetalle(fila({ datos_despues: { nombre: "X" } })), "crear");
  assert.equal(tipoDetalle(fila({})), "vacio");
});

// ------------------------------------------------------------------ renderizado del detalle
test("editar: tabla «Campo / Antes / Después» solo con lo que cambió y el resto plegado en «Ver datos completos»", () => {
  const html = pintar(DetalleAuditoria, { fila: EDICION_SEDE, sedes: SEDES });
  assert.match(html, /data-detalle-auditoria="comparar"/);
  assert.match(html, /<th[^>]*>Campo<\/th><th[^>]*>Antes<\/th><th[^>]*>Después<\/th>/);
  assert.match(html, /<th[^>]*scope="row"[^>]*>Sede<\/th><td[^>]*>E2E Sede Inactiva<\/td><td[^>]*>Sede 1<\/td>/);
  assert.match(html, /<th[^>]*scope="row"[^>]*>Activo<\/th><td[^>]*>Sí<\/td><td[^>]*>No<\/td>/);
  assert.doesNotMatch(html.split("<details")[0], />Correo<|>Nombre<|>Rol</);
  assert.match(html, /<details[^>]*data-datos-completos[\s\S]*Ver datos completos[\s\S]*<pre/);
  assert.match(html, /4 campos sin cambios/);
  assert.doesNotMatch(texto(html.split("<details")[0]), /sede_id|ADMIN_SEDE/);
});

test("crear muestra solo «Después» como tabla Campo/Valor, eliminar solo «Antes»", () => {
  const crear = pintar(DetalleAuditoria, { fila: fila({ accion: "CREAR", entidad: "sedes", datos_despues: { id: 5, nombre: "Sede Nueva", activa: true, hora_apertura: "11:00" } }), sedes: SEDES });
  assert.match(crear, /data-detalle-auditoria="crear"[\s\S]*Datos con los que se creó/);
  assert.match(crear, /<th[^>]*scope="row"[^>]*>Nombre<\/th><td[^>]*>Sede Nueva<\/td>/);
  assert.match(crear, /<th[^>]*scope="row"[^>]*>Activa<\/th><td[^>]*>Sí<\/td>/);
  assert.doesNotMatch(crear, />Antes<\/th>/);
  const eliminar = pintar(DetalleAuditoria, { fila: fila({ accion: "ELIMINAR", entidad: "categorias", datos_antes: { id: 3, nombre: "Postres", activo: false } }), sedes: SEDES });
  assert.match(eliminar, /data-detalle-auditoria="eliminar"[\s\S]*Datos que se eliminaron[\s\S]*Postres/);
});

test("iniciar sesión y exportar muestran sus metadatos sin JSON crudo", () => {
  const login = pintar(DetalleAuditoria, { fila: fila({ accion: "LOGIN", entidad: "usuarios" }), sedes: SEDES });
  assert.match(login, /Inició sesión el 09\/11\/2026, 9:05:33 p\. m\. desde la IP 127\.0\.0\.1/);
  assert.doesNotMatch(login, /<pre/);
  const exportar = pintar(DetalleAuditoria, {
    fila: fila({ accion: "EXPORTAR", entidad: "reportes", datos_despues: { sede_id: 1, fecha_desde: "2026-10-01", fecha_hasta: "2026-10-31", formato: "xlsx", modo: "ventas" } }), sedes: SEDES,
  });
  const cuerpo = exportar.split("<details")[0];
  assert.match(cuerpo, /<th[^>]*scope="row"[^>]*>Desde<\/th><td[^>]*>01\/10\/2026<\/td>/);
  assert.match(cuerpo, /<th[^>]*scope="row"[^>]*>Formato<\/th><td[^>]*>xlsx<\/td>/);
  assert.match(cuerpo, /<th[^>]*scope="row"[^>]*>Sede<\/th><td[^>]*>Sede 1<\/td>/);
  assert.doesNotMatch(cuerpo, /\{|\}/);
});

// ------------------------------------------------------------------ renderizado de la tabla
test("la tabla muestra acción con etiqueta, recurso con nombre, resumen y la sede del recurso con su ayuda", () => {
  const html = pintar(TablaAuditoria, { items: [EDICION_SEDE, fila({ id: 11, accion: "LOGIN", entidad: "usuarios", sede: { id: 1, nombre: "Sede 1" } })], sedes: SEDES, onAlternar: nada });
  assert.match(html, /data-accion="EDITAR"[^>]*>Editó</);
  assert.match(html, /data-accion="LOGIN"[^>]*>Inició sesión</);
  assert.match(html, /data-testid="auditoria-entidad"[\s\S]*?>Cuenta: Admin Sede 1</);
  assert.match(html, /data-resumen[^>]*>Sede: E2E Sede Inactiva → Sede 1/);
  assert.match(html, />Sede \(del recurso\)/);
  assert.doesNotMatch(html, /Sede a la que pertenece lo que se modificó/);          // la ayuda ya no ocupa el encabezado
  assert.match(html, /aria-label="¿Qué significa la sede del recurso\?"/);
  assert.match(html, />Global</);
  const visible = texto(html);
  assert.doesNotMatch(visible, /usuarios #|EDITAR|LOGIN/);
});

test("«Ver detalle» es un botón con aria-expanded y aria-controls que alterna con «Ocultar»", () => {
  const cerrado = pintar(TablaAuditoria, { items: [EDICION_SEDE], sedes: SEDES, onAlternar: nada });
  assert.match(cerrado, /aria-expanded="false"[^>]*aria-controls="detalle-10"[^>]*>Ver detalle</);
  const abierto = pintar(TablaAuditoria, { items: [EDICION_SEDE], sedes: SEDES, expandido: 10, onAlternar: nada });
  assert.match(abierto, /aria-expanded="true"[^>]*aria-controls="detalle-10"[^>]*>Ocultar</);
  assert.match(abierto, /<tr id="detalle-10"/);
});

test("la ayuda de «Sede (del recurso)» se abre como una nota breve desde su botón", () => {
  const html = pintar(TablaAuditoria, { items: [EDICION_SEDE], sedes: SEDES, onAlternar: nada, ayudaSedeAbierta: true });
  assert.match(html, /role="note"[^>]*data-ayuda-sede[^>]*>Sede a la que pertenece lo que se modificó/);
  assert.match(html, /aria-expanded="true"[^>]*aria-controls="[^"]+-ayuda"/);
});

test("la tabla tiene columnas de ancho definido, encabezados en una línea y se vuelve tarjetas por debajo de 768 px", () => {
  const html = pintar(TablaAuditoria, { items: [EDICION_SEDE], sedes: SEDES, onAlternar: nada });
  assert.equal((html.match(/<col[ /]/g) || []).length, 6 + 1);
  assert.match(html, /<th[^>]*class="[^"]*whitespace-nowrap[^"]*"[^>]*>Fecha \(Lima\)/);
  assert.match(html, /<table[^>]*class="[^"]*auditoria-tabla[^"]*max-md:block/);
  assert.match(html, /<thead[^>]*class="[^"]*max-md:hidden/);
  assert.match(html, /<tr data-auditoria-id="10"[^>]*class="[^"]*max-md:block[^"]*max-md:rounded/);
  assert.match(html, /<td class="[^"]*text-brand-muted[^"]*max-md:hidden" data-ip/);
});

test("la fecha va en dos líneas fijas, el correo se corta con elipsis y título, y «Ver detalle» no se parte", () => {
  const html = pintar(TablaAuditoria, { items: [EDICION_SEDE], sedes: SEDES, onAlternar: nada });
  assert.match(html, /<span class="block max-md:inline">09\/11\/2026<\/span><span[^>]*>9:05:33 p\. m\.<\/span>/);
  assert.match(html, /class="[^"]*truncate[^"]*" title="superadmin@raizandina\.pe"/);
  assert.match(html, /class="[^"]*min-h-11[^"]*whitespace-nowrap[^"]*"[^>]*>Ver detalle/);
});

test("sin eventos la tabla muestra un mensaje claro", () => {
  assert.match(pintar(TablaAuditoria, { items: [], sedes: [], onAlternar: nada }), /No hay eventos para estos filtros/);
});

test("la búsqueda en página usa el usuario, su correo y el nombre visible del recurso", () => {
  const registro = fila({ entidad: "productos", datos_despues: { nombre: "Mazamorra de Calabaza" }, usuario: { nombre: "María Quispe", email: "personal@ejemplo.test" } });
  const items = [registro, EDICION_SEDE];
  for (const consulta of ["  MARIA  ", "PERSONAL@EJEMPLO", "producto: mazamorra"]) {
    assert.deepEqual(filtrarEventosPagina(items, consulta), [registro]);
  }
  assert.deepEqual(filtrarEventosPagina(items, "sin coincidencia"), []);
  assert.deepEqual(filtrarEventosPagina(items, "  "), items);
});

// ------------------------------------------------------------------ filtros
test("el selector de usuario agrupa Personal (primero) y Clientes, y permite buscar", () => {
  const grupos = agruparUsuarios(USUARIOS);
  assert.deepEqual(grupos.map((g) => g.titulo), ["Personal", "Clientes"]);
  assert.deepEqual(grupos[0].usuarios.map((u) => u.rol), ["SUPER_ADMIN", "ADMIN_SEDE", "COCINA", "MOZO"]);
  assert.deepEqual(grupos[1].usuarios.map((u) => u.nombre), ["Ana Cliente", "Zoe Cliente"]);
  assert.deepEqual(agruparUsuarios(USUARIOS, "ADMIN").map((g) => g.titulo), ["Personal"]);
  assert.deepEqual(agruparUsuarios(USUARIOS, "zoe")[0].usuarios.map((u) => u.id), [1]);
  assert.deepEqual(agruparUsuarios(USUARIOS, "zzz"), []);
  assert.equal(truncar("a".repeat(80), 20).length, 20);
  assert.ok(truncar("a".repeat(80), 20).endsWith("…"));
  assert.equal(truncar("corto"), "corto");
});

test("el formulario trae el combobox de usuario, entidades legibles, el filtro Acción y los chips quitables", () => {
  const html = pintar(FiltrosAuditoria, {
    borrador: { ...FILTROS_AUDITORIA_VACIOS, entidad: "parametros", accion: "EDITAR" }, onCambiar: nada, onAplicar: nada, onLimpiar: nada, onQuitar: nada,
    consulta: { entidad: "parametros", accion: "EDITAR", usuario_id: "4", fecha_desde: "2026-10-01" }, usuarios: USUARIOS, sedes: SEDES, cargando: false,
  });
  assert.match(html, /role="combobox"/);
  assert.doesNotMatch(html, /<select[^>]*name="usuario_id"|Buscar usuario/);                // el buscador y la lista son un solo control
  assert.match(html, /<option value="parametros"[^>]*>Parámetro<\/option>/);
  assert.match(html, /<option value="fidelizacion_niveles"[^>]*>Niveles de fidelización<\/option>/);
  assert.match(html, /<label[^>]*for="auditoria-accion"[^>]*>Acción<\/label>/);
  assert.match(html, /<option value="EDITAR"[^>]*>Editó<\/option>/);
  assert.match(html, /aria-label="Quitar filtro Entidad: Parámetro"/);
  assert.match(html, /aria-label="Quitar filtro Acción: Editó"/);
  assert.match(html, /aria-label="Quitar filtro Usuario: Admin Sede 1"/);
  assert.match(html, /aria-label="Quitar filtro Desde: 01\/10\/2026"/);
});

test("la cuadrícula ordena la fila 1 (usuario, sede, entidad, acción) y la fila 2 (desde, hasta, botones) con 4, 2 y 1 columnas", () => {
  const html = pintar(FiltrosAuditoria, { borrador: FILTROS_AUDITORIA_VACIOS, onCambiar: nada, onAplicar: nada, onLimpiar: nada, onQuitar: nada, consulta: {}, usuarios: USUARIOS, sedes: SEDES, cargando: false });
  assert.match(html, /<form[^>]*class="[^"]*\bgrid\b[^"]*sm:grid-cols-2 xl:grid-cols-4/);
  const sinIconos = html.replace(/<svg[\s\S]*?<\/svg>/g, "");
  const orden = ["Usuario", "Sede", "Entidad", "Acción", "Desde", "Hasta", "Filtrar", "Limpiar filtros"].map((t) => sinIconos.search(new RegExp(`>\\s*${t}<`)));
  assert.ok(orden.every((n) => n > 0), "todos los controles existen");
  assert.deepEqual([...orden].sort((a, b) => a - b), orden, "en el orden pedido");
  assert.match(html, /class="[^"]*sm:col-span-2[^"]*" data-botones-filtros/);
  assert.match(html, /<label[^>]*class="[^"]*text-base/);
});

test("el combobox muestra Personal primero y Clientes después, filtra al escribir y marca la opción activa", () => {
  const abierto = pintar(ComboUsuario, { usuarios: USUARIOS, valor: "", onElegir: nada, abiertoInicial: true });
  assert.match(abierto, /aria-expanded="true"/);
  assert.match(abierto, /aria-autocomplete="list"/);
  assert.match(abierto, /role="listbox"/);
  assert.ok(abierto.indexOf(">Personal<") > 0 && abierto.indexOf(">Personal<") < abierto.indexOf(">Clientes<"));
  assert.match(abierto, /role="option"[^>]*aria-selected="true"[^>]*data-activa="true"[^>]*>Todos los usuarios/);
  assert.match(abierto, /title="Zoe Cliente · zoe@mail\.pe \(Cliente\)"/);
  assert.match(abierto, /title="Súper Admin · superadmin@raizandina\.pe \(Súper Admin\)"/);
  const filtrado = pintar(ComboUsuario, { usuarios: USUARIOS, valor: "", onElegir: nada, abiertoInicial: true, textoInicial: "cocina" });
  assert.match(filtrado, /Cocina Sede 1/);
  assert.doesNotMatch(filtrado, /Zoe Cliente|Mozo Uno|>Clientes</);
  const vacio = pintar(ComboUsuario, { usuarios: USUARIOS, valor: "", onElegir: nada, abiertoInicial: true, textoInicial: "zzz" });
  assert.match(vacio, /Ningún usuario coincide con la búsqueda/);
  const elegido = pintar(ComboUsuario, { usuarios: USUARIOS, valor: "4", onElegir: nada });
  assert.match(elegido, /value="Admin Sede 1 · admin\.sede1@raizandina\.pe"/);
});


test("Desde no puede ser posterior a Hasta: mensaje claro y Filtrar deshabilitado", () => {
  assert.equal(validarRangoFechas("2026-10-02", "2026-10-01"), "La fecha «Desde» no puede ser posterior a «Hasta». Corrige el rango.");
  assert.equal(validarRangoFechas("2026-10-01", "2026-10-01"), "");
  assert.equal(validarRangoFechas("2026-10-01", ""), "");
  assert.equal(validarRangoFechas("", ""), "");
  const html = pintar(FiltrosAuditoria, {
    borrador: { ...FILTROS_AUDITORIA_VACIOS, fecha_desde: "2026-10-05", fecha_hasta: "2026-10-01" }, onCambiar: nada, onAplicar: nada, onLimpiar: nada, onQuitar: nada,
    consulta: {}, usuarios: [], sedes: [], cargando: false,
  });
  assert.match(html, /role="alert"[^>]*>La fecha «Desde» no puede ser posterior a «Hasta»/);
  assert.match(html.replace(/<svg[\s\S]*?<\/svg>/g, ""), /<button[^>]*disabled=""[^>]*>\s*Filtrar</);
});

test("los chips nombran cada filtro y el contador usa singular y plural", () => {
  const chips = chipsDeFiltros({ sede_id: "2", entidad: "usuarios", fecha_hasta: "2026-10-31" }, { sedes: SEDES, usuarios: USUARIOS });
  assert.deepEqual(chips.map((c) => c.texto), ["Sede: E2E Sede Inactiva", "Entidad: Cuenta", "Hasta: 31/10/2026"]);
  assert.deepEqual(chipsDeFiltros({}, {}), []);
  assert.equal(textoEventos(1), "1 evento");
  assert.equal(textoEventos(25), "25 eventos");
  assert.equal(textoEventos(0), "0 eventos");
});
