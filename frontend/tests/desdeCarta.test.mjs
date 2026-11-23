// Ejecutar con: npm run test:unit
import test from "node:test";
import assert from "node:assert/strict";
import {
  aplicarATodos,
  armarCuerpo,
  cambiarUnidad,
  estadoEfectivo,
  gruposSeleccionados,
  mensajeResultado,
  resumenCreacion,
  seleccionInicial,
  validarSeleccion,
  valorInicial,
} from "../src/utils/desdeCarta.js";
import { pareceCategoriaBebida } from "../src/utils/catalogoInsumos.js";

const opciones = (nombreL, cantidadL, insumoL = null, insumoU = null) => ({
  UNIDAD: { nombre_insumo: "x", cantidad_receta: 1, insumo: insumoU },
  L: { nombre_insumo: nombreL, cantidad_receta: cantidadL, insumo: insumoL },
});

const agua = { id: 1, nombre: "Agua", estado: "SIN_CONTROL", unidad_sugerida: "UNIDAD", opciones: { UNIDAD: { nombre_insumo: "Agua", cantidad_receta: 1, insumo: null }, L: { nombre_insumo: "Agua", cantidad_receta: 0.25, insumo: null } } };
const inca = { id: 2, nombre: "Inca Kola", estado: "INSUMO_EXISTENTE", unidad_sugerida: "UNIDAD", opciones: { UNIDAD: { nombre_insumo: "Inca Kola", cantidad_receta: 1, insumo: { stock_minimo: 3 } }, L: { nombre_insumo: "Inca Kola", cantidad_receta: 0.25, insumo: null } } };
const cerveza = { id: 3, nombre: "Cerveza", estado: "CON_RECETA", unidad_sugerida: "UNIDAD", opciones: opciones("Cerveza", 0.25) };
const vaso = { id: 4, nombre: "Chicha morada (vaso)", estado: "SIN_CONTROL", unidad_sugerida: "L", opciones: opciones("Chicha morada", 0.25) };
const jarra = { id: 5, nombre: "Chicha morada (jarra)", estado: "SIN_CONTROL", unidad_sugerida: "L", opciones: opciones("Chicha morada", 1) };
const productos = [agua, inca, cerveza];

test("por defecto se marcan todos menos los que ya tienen receta", () => {
  assert.deepEqual(seleccionInicial(productos), [1, 2]);
});

test("la unidad y la cantidad de receta se proponen desde el servidor y cambian con la unidad", () => {
  assert.deepEqual(valorInicial(agua), { unidad: "UNIDAD", cantidad: "1" });
  assert.deepEqual(valorInicial(jarra), { unidad: "L", cantidad: "1" });
  const valores = cambiarUnidad({ 1: valorInicial(agua) }, agua, "L");
  assert.deepEqual(valores[1], { unidad: "L", cantidad: "0.25" });
});

test("el estado depende de la unidad elegida: solo se vincula si ya existe un insumo con esa unidad", () => {
  assert.equal(estadoEfectivo(inca, "UNIDAD"), "INSUMO_EXISTENTE");
  assert.equal(estadoEfectivo(inca, "L"), "SIN_CONTROL");
  assert.equal(estadoEfectivo(cerveza, "UNIDAD"), "CON_RECETA");
});

test("vaso y jarra de chicha forman un solo grupo (un insumo) con dos recetas", () => {
  const valores = { 4: valorInicial(vaso), 5: valorInicial(jarra) };
  const grupos = gruposSeleccionados([vaso, jarra], [4, 5], valores);
  assert.equal(grupos.length, 1);
  assert.equal(grupos[0].nombre, "Chicha morada");
  assert.deepEqual(grupos[0].productos.map((p) => p.id), [4, 5]);
  assert.deepEqual(resumenCreacion(grupos), { crear: 1, vincular: 0, recetas: 2 });
});

test("el resumen separa insumos nuevos de los vinculados y nunca cuenta los que tienen receta", () => {
  const valores = { 1: valorInicial(agua), 2: valorInicial(inca), 3: valorInicial(cerveza) };
  assert.deepEqual(resumenCreacion(gruposSeleccionados(productos, [1, 2, 3], valores)), { crear: 1, vincular: 1, recetas: 2 });
  assert.deepEqual(resumenCreacion(gruposSeleccionados(productos, [], valores)), { crear: 0, vincular: 0, recetas: 0 });
});

test("«Aplicar a todos» rellena stock y mínimo, conserva lo escrito si va vacío y no toca el mínimo de un insumo existente", () => {
  const valores = { 1: valorInicial(agua), 2: valorInicial(inca) };
  const grupos = gruposSeleccionados(productos, [1, 2], valores);
  const [gAgua, gInca] = grupos;
  const base = { [gAgua.clave]: { stock: "3", minimo: "" } };
  const res = aplicarATodos(base, grupos, { stock: "12", minimo: "5" });
  assert.deepEqual(res[gAgua.clave], { stock: "12", minimo: "5" });
  assert.deepEqual(res[gInca.clave], { stock: "12", minimo: "3" });
  assert.deepEqual(aplicarATodos(base, [gAgua], { stock: "", minimo: "4" })[gAgua.clave], { stock: "3", minimo: "4" });
});

test("valida stock y mínimo por insumo y la cantidad de receta por producto (0 permitido en stock, no en receta)", () => {
  const valores = { 4: valorInicial(vaso), 5: { unidad: "L", cantidad: "0" } };
  const [grupo] = gruposSeleccionados([vaso, jarra], [4, 5], valores);
  const errores = validarSeleccion([grupo], { [grupo.clave]: { stock: "0", minimo: "" } }, valores);
  assert.ok(errores[`g:${grupo.clave}`].minimo && !errores[`g:${grupo.clave}`].stock);
  assert.ok(errores["p:5"].cantidad);
  assert.equal(errores["p:4"], undefined);
  assert.deepEqual(validarSeleccion([grupo], { [grupo.clave]: { stock: "10", minimo: "2" } }, { 4: valorInicial(vaso), 5: valorInicial(jarra) }), {});
});

test("el cuerpo del POST lleva unidad, cantidad de receta y el stock del insumo en cada producto marcado", () => {
  const valores = { 1: valorInicial(agua), 3: valorInicial(cerveza), 4: valorInicial(vaso), 5: { unidad: "L", cantidad: " 1.5 " } };
  const [gAgua, gChicha] = gruposSeleccionados([agua, cerveza, vaso, jarra], [1, 3, 4, 5], valores);
  const stocks = { [gAgua.clave]: { stock: " 6 ", minimo: "2" }, [gChicha.clave]: { stock: "10", minimo: "2" } };
  const cuerpo = armarCuerpo([agua, cerveza, vaso, jarra], [1, 3, 4, 5], valores, stocks);
  assert.deepEqual(cuerpo, {
    items: [
      { producto_id: 1, unidad: "UNIDAD", cantidad_receta: "1", stock_actual: "6", stock_minimo: "2" },
      { producto_id: 4, unidad: "L", cantidad_receta: "0.25", stock_actual: "10", stock_minimo: "2" },
      { producto_id: 5, unidad: "L", cantidad_receta: "1.5", stock_actual: "10", stock_minimo: "2" },
    ],
  });
});

test("las categorías de bebidas se reconocen por palabra completa y los platos no", () => {
  ["Bebidas", "Gaseosas y aguas", "Cafés e infusiones", "Tragos", "Jugos naturales", "Chichas"].forEach((n) => assert.equal(pareceCategoriaBebida(n), true, n));
  ["Pollos a la brasa", "Aguadito de pollo", "Platos de fondo", "Postres"].forEach((n) => assert.equal(pareceCategoriaBebida(n), false, n));
});

test("el mensaje de resultado concuerda en singular y plural", () => {
  assert.equal(mensajeResultado({ insumos_creados: 5, insumos_reutilizados: 0, recetas_creadas: 5, omitidos: [] }), "Se crearon 5 insumos y 5 recetas.");
  assert.equal(mensajeResultado({ insumos_creados: 1, insumos_reutilizados: 0, recetas_creadas: 1, omitidos: [] }), "Se creó 1 insumo y 1 receta.");
  assert.equal(
    mensajeResultado({ insumos_creados: 2, insumos_reutilizados: 1, recetas_creadas: 3, omitidos: [{}] }),
    "Se crearon 2 insumos, se vinculó 1 insumo existente y 3 recetas. Se omitió 1 producto que ya tenía receta."
  );
});
