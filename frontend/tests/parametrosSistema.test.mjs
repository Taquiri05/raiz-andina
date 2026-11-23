// Parámetros del sistema del Súper Admin: lógica pura (formato, validación, búsqueda, grupos) y renderizado real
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
        export { MemoryRouter } from "react-router-dom";
        export * from "@/utils/parametros";
        export { SeccionParametros, FilaParametro, EsqueletoParametros, BarraParametros, Resaltado } from "@/components/parametros/SeccionesParametros";
        export { ModalEditarParametro } from "@/components/parametros/ModalEditarParametro";
      `,
    },
    bundle: true, write: false, platform: "node", format: "cjs", jsx: "automatic",
    alias: { "@": path.join(raiz, "src") },
    loader: { ".js": "jsx", ".png": "dataurl", ".svg": "dataurl" },
    define: { "import.meta.env": "{}", "import.meta.env.DEV": "false", "process.env.NODE_ENV": '"test"' },
    logLevel: "silent",
  });
  const archivo = path.join(os.tmpdir(), `parametros-${process.pid}.cjs`);
  fs.writeFileSync(archivo, resultado.outputFiles[0].text);
  m = require(archivo);
  fs.rmSync(archivo, { force: true });
});

const P = (extra) => ({
  id: 1, sede_id: null, clave: "tiempo_prep_promedio_min", valor: "15", grupo: "Pedidos", nombre: "Tiempo promedio de preparación",
  descripcion: "Base del tiempo estimado que ve el cliente.", referencia: "RF-PED-06", unidad: "minutos", tipo: "entero",
  minimo: "1", maximo: "120", valor_defecto: "15", solo_lectura: false, modificado_en: null, modificado_por: null, ...extra,
});
const COSTO = P({ id: 2, clave: "costo_delivery_fijo", valor: "5.00", nombre: "Costo fijo de delivery", unidad: "S/", tipo: "soles", minimo: "0", maximo: "50", valor_defecto: "5.00", descripcion: "Monto que se cobra por llevar un pedido a domicilio." });
const SOLICITUDES = P({ id: 3, clave: "lista_espera_max_activas", valor: "3", grupo: "Lista de espera", nombre: "Máximo de solicitudes activas", unidad: "solicitudes", maximo: "10", valor_defecto: "3", descripcion: "Solicitudes que una persona puede tener a la vez." });
const PUNTOS = P({ id: 4, clave: "puntos_por_sol", valor: "1", grupo: "Fidelización", nombre: "Puntos por cada S/ 1.00", unidad: "puntos", tipo: "decimal", minimo: "0.01", maximo: "100", valor_defecto: "1", solo_lectura: true, descripcion: "Puntos que gana el cliente por cada sol." });
const MULT = P({ id: 5, clave: "multiplicador_oro", valor: "1.50", grupo: "Fidelización", nombre: "Multiplicador Oro", unidad: "veces", tipo: "decimal", minimo: "1", maximo: "5", valor_defecto: "1.5", solo_lectura: true, descripcion: "Veces que se multiplican los puntos." });
const TODOS = [P(), COSTO, SOLICITUDES, PUNTOS, MULT];

const pintar = (Componente, props) =>
  m.renderToString(m.React.createElement(m.MemoryRouter, null, m.React.createElement(Componente, props))).replaceAll("<!-- -->", "");
const texto = (html) => html.replace(/<[^>]+>/g, " ");
const nada = () => {};

// ------------------------------------------------------------------ lógica pura
test("los valores se muestran con su unidad en singular y plural y con el formato del sistema", () => {
  assert.equal(m.formatearValorParametro(COSTO), "S/ 5.00");
  assert.equal(m.formatearValorParametro(P({ valor: "1" })), "1 minuto");
  assert.equal(m.formatearValorParametro(P({ valor: "15" })), "15 minutos");
  assert.equal(m.formatearValorParametro(PUNTOS), "1 punto");
  assert.equal(m.formatearValorParametro(P({ ...PUNTOS, valor: "2" })), "2 puntos");
  assert.equal(m.formatearValorParametro(SOLICITUDES), "3 solicitudes");
  assert.equal(m.formatearValorParametro(P({ ...SOLICITUDES, valor: "1" })), "1 solicitud");
  assert.equal(m.formatearValorParametro(MULT), "1.5 veces");
  assert.equal(m.formatearValorParametro(P({ ...MULT, valor: "1" })), "1 vez");
  assert.equal(m.formatearValorParametro(P({ unidad: "", tipo: "texto", valor: "Raíz Andina" })), "Raíz Andina");
});

test("el rango permitido y el sufijo del campo usan la unidad del parámetro", () => {
  assert.equal(m.rangoParametro(P()), "1 a 120 minutos");
  assert.equal(m.rangoParametro(COSTO), "S/ 0.00 a S/ 50.00");
  assert.equal(m.rangoParametro(MULT), "1 a 5 veces");
  assert.equal(m.sufijoParametro(COSTO), "soles");
  assert.equal(m.sufijoParametro(P()), "minutos");
});

test("la validación del campo habla español, acepta coma o punto y respeta rango y tipo", () => {
  assert.equal(m.validarValorParametro(P(), "20"), "");
  assert.match(m.validarValorParametro(P(), ""), /Escribe un valor/);
  assert.match(m.validarValorParametro(P(), "0"), /entre 1 y 120 minutos/);
  assert.match(m.validarValorParametro(P(), "121"), /entre 1 y 120 minutos/);
  assert.match(m.validarValorParametro(P(), "abc"), /número entero entre 1 y 120 minutos/);
  assert.match(m.validarValorParametro(P(), "15,5"), /número entero/);
  assert.equal(m.validarValorParametro(COSTO, "7,5"), "");
  assert.equal(m.validarValorParametro(COSTO, "7.50"), "");
  assert.match(m.validarValorParametro(COSTO, "51"), /entre S\/ 0\.00 y S\/ 50\.00/);
  assert.match(m.validarValorParametro(COSTO, "5.123"), /2 decimales/);
  assert.equal(m.validarValorParametro(MULT, "1,25"), "");
  assert.equal(m.valorParaEnviar(" 7,5 "), "7.5");
});

test("el cambio se resume como «Antes → Después» y se detecta el mismo valor", () => {
  assert.deepEqual(m.resumenCambio(COSTO, "7,5"), { antes: "S/ 5.00", despues: "S/ 7.50" });
  assert.deepEqual(m.resumenCambio(P(), "1"), { antes: "15 minutos", despues: "1 minuto" });
  assert.equal(m.esMismoValor(COSTO, "5"), true);
  assert.equal(m.esMismoValor(COSTO, "5,00"), true);
  assert.equal(m.esMismoValor(COSTO, "6"), false);
});

test("las secciones siguen el orden fijo, ocultan las vacías y mandan lo desconocido a «Otros»", () => {
  const grupos = m.agruparParametros([...TODOS, P({ id: 9, clave: "x", grupo: "Rarísimo", nombre: "Raro" })]);
  assert.deepEqual(grupos.map((g) => g.id), ["Pedidos", "Lista de espera", "Fidelización", "Otros"]);
  assert.equal(grupos.find((g) => g.id === "Pedidos").parametros.length, 2);
  assert.equal(grupos.find((g) => g.id === "Otros").parametros[0].nombre, "Raro");
});

test("el buscador filtra por nombre o descripción sin tildes ni mayúsculas", () => {
  assert.deepEqual(m.filtrarParametros(TODOS, "PREPARACION").map((p) => p.id), [1]);
  assert.deepEqual(m.filtrarParametros(TODOS, "delivery").map((p) => p.id), [2]);
  assert.deepEqual(m.filtrarParametros(TODOS, "A DOMICILIO").map((p) => p.id), [2]);   // descripción
  assert.deepEqual(m.filtrarParametros(TODOS, "zzz"), []);
  assert.equal(m.filtrarParametros(TODOS, "  ").length, 5);
});

test("«Modificado el …» usa la fecha de Lima en dd/mm/aaaa y quien lo hizo", () => {
  assert.equal(m.textoModificado(P({ modificado_en: "2026-11-09T21:05:00", modificado_por: "Ana Quispe" })), "Modificado el 09/11/2026 por Ana Quispe");
  assert.equal(m.textoModificado(P({ modificado_en: "2026-11-09T21:05:00" })), "Modificado el 09/11/2026");
  assert.equal(m.textoModificado(P()), "");
});

// ------------------------------------------------------------------ renderizado
const seccion = (id, parametros, extra = {}) => ({ ...m.agruparParametros(parametros).find((g) => g.id === id), ...extra });
const props = (grupo) => ({ grupo, nombreDeSede: () => "Sede Centro", onEditar: nada });

test("una sección lleva título, una línea explicativa y filas con nombre, descripción, valor y «Editar»", () => {
  const html = pintar(m.SeccionParametros, props(seccion("Pedidos", TODOS)));
  assert.match(html, /<h3[^>]*>Pedidos<\/h3>/);
  assert.match(html, /Tiempos estimados, avisos de demora/);
  assert.match(html, /<svg/);                                                      // ícono del título
  assert.match(html, /Tiempo promedio de preparación/);
  assert.match(html, /Base del tiempo estimado que ve el cliente\./);
  assert.match(html, /data-valor[^>]*>15 minutos</);
  assert.match(html, /data-valor[^>]*>S\/ 5\.00</);
  assert.match(html, /aria-label="Editar Costo fijo de delivery"/);
  assert.equal((html.match(/Editar<\/button>/g) || []).length, 2);
});

test("la clave técnica y la referencia quedan en un detalle plegable, no a la vista", () => {
  const html = pintar(m.SeccionParametros, props(seccion("Pedidos", TODOS)));
  assert.match(html, /<details[\s\S]*<summary[^>]*>Ver detalle<\/summary>[\s\S]*tiempo_prep_promedio_min[\s\S]*RF-PED-06/);
  assert.doesNotMatch(texto(html.replace(/<details[\s\S]*?<\/details>/g, "")), /tiempo_prep_promedio_min|RF-PED-06/);
});

test("un parámetro modificado muestra la etiqueta «Modificado el …» con quien lo hizo", () => {
  const html = pintar(m.SeccionParametros, props(seccion("Pedidos", [P({ modificado_en: "2026-11-09T21:05:00", modificado_por: "Ana Quispe" })])));
  assert.match(html, /data-modificado[^>]*>Modificado el 09\/11\/2026 por Ana Quispe</);
  const sin = pintar(m.SeccionParametros, props(seccion("Pedidos", [P()])));
  assert.doesNotMatch(sin, /Modificado el/);
});

test("Fidelización es de solo lectura: aviso, botón a su pestaña y ninguna fila con «Editar»", () => {
  const html = pintar(m.SeccionParametros, props(seccion("Fidelización", TODOS)));
  assert.match(html, /Estos valores se administran en la pestaña Fidelización/);
  assert.match(html, /href="\/super-admin\/fidelizacion"[^>]*>Ir a Fidelización</);
  assert.doesNotMatch(html, /Editar<\/button>|aria-label="Editar/);
  assert.match(html, /data-valor[^>]*>1 punto</);
  assert.match(html, /data-valor[^>]*>1\.5 veces</);
});

test("un parámetro de una sede se rotula con su sede y la lista de espera usa singular y plural", () => {
  const html = pintar(m.SeccionParametros, props(seccion("Lista de espera", [SOLICITUDES, P({ ...SOLICITUDES, id: 8, sede_id: 1, valor: "1" })])));
  assert.match(html, /data-valor[^>]*>3 solicitudes</);
  assert.match(html, /data-valor[^>]*>1 solicitud</);
  assert.match(html, /Solo Sede Centro/);
});

test("el diálogo de edición muestra nombre, descripción, sufijo, rango, valor por defecto y restablecer", () => {
  const html = pintar(m.ModalEditarParametro, { parametro: COSTO, onGuardar: nada, onCancelar: nada });
  assert.match(html, /role="dialog"/);
  assert.match(html, /Costo fijo de delivery/);
  assert.match(html, /name="valor"/);
  assert.match(html, /value="5\.00"/);
  assert.match(html, /data-sufijo[^>]*>soles</);
  assert.match(html, /data-rango[^>]*>Rango permitido: S\/ 0\.00 a S\/ 50\.00</);
  assert.match(html, /data-defecto[^>]*>Valor por defecto: S\/ 5\.00</);
  assert.match(html, /Restablecer valor por defecto/);
  assert.match(html, />Guardar</);
  assert.match(html, />Cancelar</);
  const minutos = pintar(m.ModalEditarParametro, { parametro: P(), onGuardar: nada, onCancelar: nada });
  assert.match(minutos, /Rango permitido: 1 a 120 minutos/);
  assert.match(minutos, /Valor por defecto: 15 minutos/);
});

test("el diálogo muestra el error por campo en español y, al confirmar, «Antes → Después»", () => {
  const conError = pintar(m.ModalEditarParametro, { parametro: P(), valorInicial: "500", errorInicial: "El valor debe estar entre 1 y 120 minutos.", onGuardar: nada, onCancelar: nada });
  assert.match(conError, /role="alert"[^>]*>El valor debe estar entre 1 y 120 minutos\./);
  assert.match(conError, /aria-invalid="true"/);
  const confirmar = pintar(m.ModalEditarParametro, { parametro: COSTO, valorInicial: "7,5", pasoInicial: "confirmar", onGuardar: nada, onCancelar: nada });
  assert.match(confirmar, /Antes: <strong>S\/ 5\.00<\/strong>/);
  assert.match(confirmar, /Después: <strong>S\/ 7\.50<\/strong>/);
  assert.match(confirmar, /Confirmar y aplicar/);
  assert.match(confirmar, />Volver</);
  assert.doesNotMatch(confirmar, /name="valor"/);
});

test("el esqueleto de carga es un estado accesible", () => {
  const html = pintar(m.EsqueletoParametros, {});
  assert.match(html, /role="status"/);
  assert.match(html, /aria-busy="true"/);
  assert.match(html, /Cargando parámetros/);
});

// ------------------------------------------------------------------ navegación por grupos, búsqueda y filas compactas
const TODOS_GRUPOS = [
  P({ id: 1 }), P({ id: 11, nombre: "Aviso de demora", grupo: "Pedidos" }), COSTO,
  P({ id: 12, clave: "pedido_pago_expira_min", grupo: "Pagos", nombre: "Vigencia del pago pendiente", descripcion: "Minutos que espera un pedido su pago." }),
  P({ id: 13, clave: "reserva_duracion_min", grupo: "Reservas", nombre: "Duración de una reserva", descripcion: "Tiempo que se considera ocupada una mesa." }),
  SOLICITUDES, PUNTOS, MULT,
];
const barra = (extra = {}) => pintar(m.BarraParametros, {
  busqueda: "", onBuscar: nada, pestanas: m.pestanasDeGrupos(TODOS_GRUPOS), activa: "Pedidos", onElegir: nada, ...extra,
});

test("las pestañas muestran cada grupo con su contador y Pedidos es la pestaña por defecto", () => {
  const pestanas = m.pestanasDeGrupos(TODOS_GRUPOS);
  assert.deepEqual(pestanas, [
    { id: "Pedidos", cantidad: 3 }, { id: "Pagos", cantidad: 1 }, { id: "Reservas", cantidad: 1 },
    { id: "Lista de espera", cantidad: 1 }, { id: "Fidelización", cantidad: 2 },
  ]);                                                                              // «Otros» no aparece si no existe
  assert.equal(m.resolverPestana(null, pestanas), "Pedidos");
  assert.equal(m.resolverPestana("Reservas", pestanas), "Reservas");
  assert.equal(m.resolverPestana("Inexistente", pestanas), "Pedidos");
  assert.equal(m.resolverPestana(null, pestanas.filter((p) => p.id !== "Pedidos")), "Pagos");
  assert.deepEqual(m.pestanasDeGrupos([...TODOS_GRUPOS, P({ id: 20, grupo: "Otros" })]).at(-1), { id: "Otros", cantidad: 1 });
  const html = barra();
  assert.match(html, /role="tablist"/);
  assert.equal((html.match(/role="tab"/g) || []).length, 5);
  assert.match(html, /aria-selected="true"[^>]*>Pedidos <span[^>]*>\(3\)/);
  assert.match(html, /aria-selected="false"[^>]*tabindex="-1"[^>]*>Pagos <span[^>]*>\(1\)/);
  assert.match(html, />Fidelización <span[^>]*>\(2\)/);
  assert.match(html, /aria-controls="parametros-panel"/);
});

test("un solo grupo se ve a la vez: la lista se arma con el grupo de la pestaña activa", () => {
  const visibles = (activa) => m.agruparParametros(TODOS_GRUPOS).filter((g) => g.id === activa);
  assert.equal(visibles("Pedidos").length, 1);
  assert.equal(visibles("Pedidos")[0].parametros.length, 3);
  assert.equal(visibles("Reservas")[0].parametros[0].nombre, "Duración de una reserva");
});

test("la barra es fija, tiene fondo sólido y se desplaza horizontalmente sin partir el texto", () => {
  const html = barra();
  assert.match(html, /data-barra-parametros[^>]*class="sticky top-0 z-30[^"]*bg-brand-cream[^"]*shadow-/);
  assert.match(html, /data-scroll-interno[^>]*class="[^"]*overflow-x-auto/);
  assert.match(html, /class="[^"]*shrink-0 whitespace-nowrap/);
});

test("al buscar se oculta la barra de pestañas pero queda el buscador", () => {
  const html = barra({ busqueda: "reserva" });
  assert.doesNotMatch(html, /role="tablist"/);
  assert.match(html, /id="parametros-buscar"[^>]*value="reserva"/);
  assert.match(barra({ busqueda: "  " }), /role="tablist"/);
});

test("un grupo con 6 o más parámetros usa dos columnas solo en pantallas de 1280 px o más", () => {
  assert.equal(m.columnasDeGrupo(6, 1280), 2);
  assert.equal(m.columnasDeGrupo(9, 1920), 2);
  assert.equal(m.columnasDeGrupo(6, 1279), 1);
  assert.equal(m.columnasDeGrupo(5, 1920), 1);
  assert.equal(m.columnasDeGrupo(1, 390), 1);
  const grupo = { ...m.agruparParametros(TODOS_GRUPOS).find((g) => g.id === "Pedidos") };
  assert.match(pintar(m.SeccionParametros, { ...props(grupo), columnas: 2 }), /data-columnas="2"[\s\S]*grid-cols-2/);
  assert.match(pintar(m.SeccionParametros, { ...props(grupo), columnas: 1 }), /grid-cols-1/);
});

test("la memoria de la pestaña funciona con sessionStorage y sin él", () => {
  const datos = new Map();
  const almacen = { getItem: (k) => datos.get(k) ?? null, setItem: (k, v) => datos.set(k, v) };
  assert.equal(m.leerPestanaGuardada(almacen), null);
  assert.equal(m.guardarPestana("Reservas", almacen), true);
  assert.equal(m.leerPestanaGuardada(almacen), "Reservas");
  assert.equal(m.leerPestanaGuardada(null), null);                               // sin sessionStorage
  assert.equal(m.guardarPestana("Pagos", null), false);
  const roto = { getItem: () => { throw new Error("bloqueado"); }, setItem: () => { throw new Error("bloqueado"); } };
  assert.equal(m.leerPestanaGuardada(roto), null);                               // lanza: la página sigue funcionando
  assert.equal(m.guardarPestana("Pagos", roto), false);
  assert.equal(m.resolverPestana(m.leerPestanaGuardada(roto), m.pestanasDeGrupos(TODOS_GRUPOS)), "Pedidos");
});

test("la búsqueda reúne resultados de varios grupos, agrupados, con el contador y el texto resaltado", () => {
  assert.deepEqual(m.filtrarParametros(TODOS_GRUPOS, "pago").map((p) => p.id), [12]);
  const varios = m.filtrarParametros(TODOS_GRUPOS, "tiempo");
  const grupos = m.agruparParametros(varios);
  assert.ok(grupos.length >= 2, "resultados de más de un grupo");
  assert.equal(m.textoResultados(1), "1 resultado");
  assert.equal(m.textoResultados(3), "3 resultados");
  assert.equal(m.textoResultados(0), "0 resultados");
  const html = pintar(m.SeccionParametros, { ...props(grupos[0]), busqueda: "tiempo" });
  assert.match(html, /<mark[^>]*data-coincidencia[^>]*>[Tt]iempo<\/mark>/);
});

test("el resaltado ignora tildes y mayúsculas y conserva el texto original", () => {
  assert.deepEqual(m.resaltarCoincidencias("Preparación del Pedido", "PREPARACION"), [
    { texto: "Preparación", coincide: true }, { texto: " del Pedido", coincide: false },
  ]);
  assert.deepEqual(m.resaltarCoincidencias("Costo de delivery", "de"), [
    { texto: "Costo ", coincide: false }, { texto: "de", coincide: true }, { texto: " ", coincide: false },
    { texto: "de", coincide: true }, { texto: "livery", coincide: false },
  ]);
  assert.deepEqual(m.resaltarCoincidencias("Hola", ""), [{ texto: "Hola", coincide: false }]);
  assert.deepEqual(m.resaltarCoincidencias("Hola", "zzz"), [{ texto: "Hola", coincide: false }]);
});

test("la fila es compacta: descripción de 2 líneas como máximo, modificado en una línea pequeña, valor y botón lado a lado", () => {
  const html = pintar(m.FilaParametro, { parametro: P({ modificado_en: "2026-11-09T21:05:00", modificado_por: "Ana" }), nombreSede: "x", onEditar: nada });
  assert.match(html, /data-descripcion[^>]*class="[^"]*line-clamp-2|class="[^"]*line-clamp-2[^"]*"[^>]*data-descripcion/);
  assert.match(html, /<p data-modificado[^>]*class="[^"]*text-sm[^"]*"[^>]*>Modificado el 09\/11\/2026 por Ana/);
  assert.match(html, /sm:flex-row sm:items-center sm:justify-between/);
  assert.match(html, /flex shrink-0 items-center gap-3[\s\S]*data-valor[\s\S]*Editar<\/button>/);   // valor y botón en la misma línea
  assert.match(html, /<summary[^>]*>Ver detalle<\/summary>/);
});

test("Fidelización no tiene botones Editar ni en la búsqueda", () => {
  const grupos = m.agruparParametros(m.filtrarParametros(TODOS_GRUPOS, "puntos"));
  const fidel = grupos.find((g) => g.id === "Fidelización");
  assert.ok(fidel);
  const html = pintar(m.SeccionParametros, { ...props(fidel), busqueda: "puntos" });
  assert.doesNotMatch(html, /Editar<\/button>|aria-label="Editar/);
  assert.match(html, /Estos valores se administran en la pestaña Fidelización/);
});

test("el estado vacío de la búsqueda: nada que mostrar", () => {
  assert.deepEqual(m.filtrarParametros(TODOS_GRUPOS, "zzzz"), []);
  assert.deepEqual(m.agruparParametros(m.filtrarParametros(TODOS_GRUPOS, "zzzz")), []);
});
