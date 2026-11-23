// Ejecutar con: npm run test:unit  (runner integrado de Node, sin dependencias nuevas).
import test from "node:test";
import assert from "node:assert/strict";
import { formatearNombre } from "../src/utils/nombres.js";
import { filasResumen, limpio, textoPersonas, textoTipoMesa, unirConfirmacion } from "../src/utils/resumenReserva.js";

const SEDE = { nombre: "Sede Centro", direccion: "Jr. Lima 123" };
// Lo que responde hoy POST /api/reservas: sin num_personas ni tipo_ocasion.
const RESPUESTA_POST = { id: 7, codigo_confirmacion: "RES-K7M2", mesa: { numero: 12 }, fecha: "2026-12-05", hora: "19:30:00", estado: "pendiente" };
const FORMULARIO = { num_personas: 4, tipo_ocasion: "familiar", fecha: "2026-12-05", hora: "19:30" };
// Lo que responde GET /api/reservas/codigo/:codigo.
const CONSULTA = { id: 7, codigo_confirmacion: "RES-K7M2", estado: "pendiente", fecha: "2026-12-05", hora: "19:30:00", num_personas: 1, tipo_ocasion: "romantica", sede_id: 1, mesa_numero: 3, cliente_nombre: "Ana Torres" };

const textoDe = (filas) => filas.map((f) => [f.etiqueta, f.valor, f.apoyo].filter(Boolean).join(" ")).join(" | ");
const sinBasura = (texto) => assert.doesNotMatch(texto, /undefined|null|NaN/);

test("la confirmación completa personas y tipo con lo enviado en el formulario", () => {
  const filas = filasResumen({ reserva: unirConfirmacion(RESPUESTA_POST, FORMULARIO), sede: SEDE, sedeId: 1 });
  const por = Object.fromEntries(filas.map((f) => [f.clave, f.valor]));
  assert.equal(por.personas, "4 personas");
  assert.equal(por.tipo, "Familiar");
  assert.equal(por.mesa, "Mesa #12");
  assert.equal(por.sede, "Sede Centro");
  assert.equal(por.fecha, "05/12/2026 (sábado)");
  assert.equal(por.hora, "7:30 p. m.");
  assert.ok(filas.every((f) => f.valor), "todas las filas tienen valor");
  sinBasura(textoDe(filas));
});

test("la respuesta del servidor tiene prioridad sobre el formulario", () => {
  const unido = unirConfirmacion({ ...RESPUESTA_POST, num_personas: 2 }, FORMULARIO);
  assert.equal(unido.num_personas, 2);
});

test("sin personas ni tipo (respuesta sola) la fila se omite: nunca muestra «undefined personas»", () => {
  const filas = filasResumen({ reserva: RESPUESTA_POST, sede: null, sedeId: 1 });
  const por = Object.fromEntries(filas.map((f) => [f.clave, f.valor]));
  assert.equal(por.personas, null);
  assert.equal(por.tipo, null);
  assert.equal(por.sede, "Sede 1");
  sinBasura(textoDe(filas));
});

test("la consulta por código muestra todos los campos sin «undefined»", () => {
  const filas = filasResumen({ reserva: CONSULTA, sede: SEDE, sedeId: 1, incluirNombre: true });
  const por = Object.fromEntries(filas.map((f) => [f.clave, f.valor]));
  assert.equal(por.nombre, "Ana Torres");
  assert.equal(por.personas, "1 persona");
  assert.equal(por.tipo, "Mesa íntima");
  assert.equal(por.mesa, "Mesa #3");
  assert.ok(filas.every((f) => f.valor));
  sinBasura(textoDe(filas));
});

test("datos rotos no se pintan", () => {
  for (const malo of [undefined, null, "", "undefined personas", NaN]) assert.equal(limpio(malo), null);
  assert.equal(textoPersonas(undefined), null);
  assert.equal(textoPersonas("x"), null);
  assert.equal(textoPersonas(0), null);
  assert.equal(textoTipoMesa("inventado"), null);
  const filas = filasResumen({ reserva: { num_personas: undefined, tipo_ocasion: undefined, cliente_nombre: "undefined" }, incluirNombre: true });
  assert.ok(filas.every((f) => f.valor === null));
});

test("el nombre va en su fila y las mayúsculas sostenidas se presentan en formato Título", () => {
  const filas = filasResumen({ reserva: { ...CONSULTA, cliente_nombre: "JHONATAN CONDE TAQUIRI" }, sede: SEDE, sedeId: 1, incluirNombre: true });
  const por = Object.fromEntries(filas.map((f) => [f.clave, f.valor]));
  assert.equal(por.nombre, "Jhonatan Conde Taquiri");
  assert.equal(por.personas, "1 persona");
  assert.ok(!por.nombre.includes("persona"));
});

test("formatearNombre: corrige mayúsculas/minúsculas sostenidas y respeta el resto", () => {
  assert.equal(formatearNombre("JHONATAN CONDE TAQUIRI"), "Jhonatan Conde Taquiri");
  assert.equal(formatearNombre("MARÍA DE LOS ÁNGELES PÉREZ"), "María de los Ángeles Pérez");
  assert.equal(formatearNombre("juan  perez"), "Juan Perez");
  assert.equal(formatearNombre("Cliente E2E"), "Cliente E2E");
  assert.equal(formatearNombre("María de los Ángeles"), "María de los Ángeles");
  assert.equal(formatearNombre(null), "");
});
