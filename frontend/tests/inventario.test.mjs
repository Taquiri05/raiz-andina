// Ejecutar con: npm run test:unit
import test from "node:test";
import assert from "node:assert/strict";
import {
  cantidadConSigno,
  cantidadConUnidad,
  capacidadDeReceta,
  contarInsumos,
  estadoStock,
  filtrarInsumosPorEstado,
  productosQueUsan,
  ordenarInsumos,
  porcentajeNivel,
  simboloUnidad,
} from "../src/utils/inventario.js";

const insumo = (id, nombre, stock, minimo, unidad = "KG") => ({ id, nombre, stock_actual: stock, stock_minimo: minimo, unidad });

test("las unidades nunca salen en mayúsculas y UNIDAD concuerda en plural", () => {
  assert.equal(simboloUnidad("KG"), "kg");
  assert.equal(simboloUnidad("ML"), "ml");
  assert.equal(simboloUnidad("L"), "L");
  assert.equal(cantidadConUnidad(2, "KG"), "2 kg");
  assert.equal(cantidadConUnidad(1, "UNIDAD"), "1 unidad");
  assert.equal(cantidadConUnidad(12, "UNIDAD"), "12 unidades");
  assert.equal(cantidadConSigno(3, "KG"), "+3 kg");
  assert.equal(cantidadConSigno(-4, "KG"), "−4 kg");
});

test("estado de stock: agotado, bajo (en o bajo el mínimo) o disponible", () => {
  assert.equal(estadoStock(insumo(1, "A", 0, 5)), "AGOTADO");
  assert.equal(estadoStock(insumo(2, "B", 5, 5)), "BAJO");
  assert.equal(estadoStock(insumo(3, "C", "2.5", "3")), "BAJO");
  assert.equal(estadoStock(insumo(4, "D", 6, 5)), "DISPONIBLE");
});

test("la barra de nivel va de 0 a 100 y llena con el doble del mínimo", () => {
  assert.equal(porcentajeNivel(insumo(1, "A", 0, 5)), 0);
  assert.equal(porcentajeNivel(insumo(2, "B", 5, 5)), 50);
  assert.equal(porcentajeNivel(insumo(3, "C", 50, 5)), 100);
  assert.equal(porcentajeNivel(insumo(4, "D", 3, 0)), 100);
  assert.ok(porcentajeNivel(insumo(5, "E", 0.01, 100)) >= 4);
});

test("el orden pone primero los críticos y luego por nivel y nombre", () => {
  const lista = [insumo(1, "Zanahoria", 20, 5), insumo(2, "Ají", 0, 3), insumo(3, "Papa", 4, 5), insumo(4, "Arroz", 2, 5), insumo(5, "Cebolla", 20, 5)];
  assert.deepEqual(ordenarInsumos(lista).map((i) => i.nombre), ["Ají", "Arroz", "Papa", "Cebolla", "Zanahoria"]);
  assert.deepEqual(ordenarInsumos(lista, "nombre").map((i) => i.nombre), ["Ají", "Arroz", "Cebolla", "Papa", "Zanahoria"]);
});

test("los contadores separan agotados de stock bajo", () => {
  const lista = [insumo(1, "A", 0, 3), insumo(2, "B", 1, 3), insumo(3, "C", 10, 3), insumo(4, "D", 3, 3)];
  assert.deepEqual(contarInsumos(lista), { total: 4, bajos: 2, agotados: 1, desactivados: 0 });
  assert.deepEqual(contarInsumos([]), { total: 0, bajos: 0, agotados: 0, desactivados: 0 });
});

test("los desactivados no cuentan en el resumen y se ocultan por defecto", () => {
  const lista = [
    insumo(1, "A", 0, 3),
    { ...insumo(2, "B", 0, 3), activo: false },
    { ...insumo(3, "C", 1, 3), activo: false },
    { ...insumo(4, "D", 10, 3), activo: true },
  ];
  assert.deepEqual(contarInsumos(lista), { total: 2, bajos: 0, agotados: 1, desactivados: 2 });
  assert.deepEqual(filtrarInsumosPorEstado(lista).map((i) => i.id), [1, 4]);
  assert.deepEqual(filtrarInsumosPorEstado(lista, "DESACTIVADOS").map((i) => i.id), [2, 3]);
  assert.deepEqual(filtrarInsumosPorEstado(lista, "TODOS").map((i) => i.id), [1, 2, 3, 4]);
  assert.deepEqual(filtrarInsumosPorEstado(lista, "AGOTADO").map((i) => i.id), [1]);
});

test("productosQueUsan lista los productos que llevan el insumo en su receta", () => {
  const recetas = [
    { producto: { id: 1, nombre: "Pollo" }, ingredientes: [{ insumo_id: 7 }, { insumo_id: 8 }] },
    { producto: { id: 2, nombre: "Sopa" }, ingredientes: [{ insumo_id: "8" }] },
    { producto: { id: 3, nombre: "Postre" }, ingredientes: [] },
  ];
  assert.deepEqual(productosQueUsan(8, recetas).map((p) => p.nombre), ["Pollo", "Sopa"]);
  assert.deepEqual(productosQueUsan(99, recetas), []);
  assert.deepEqual(productosQueUsan(7, undefined), []);
});

test("la receta indica cuántos platos alcanzan y qué insumo limita", () => {
  const insumos = [insumo(1, "Pollo", 10, 2), insumo(2, "Papa", 1.5, 1)];
  const receta = [{ insumo_id: 1, cantidad: "0.5" }, { insumo_id: "2", cantidad: "0.4" }];
  const { platos, limitante } = capacidadDeReceta(receta, insumos);
  assert.equal(platos, 3);
  assert.equal(limitante.nombre, "Papa");
});

test("si falta insumo para un plato, el plato quedaría agotado; sin receta no hay dato", () => {
  const insumos = [insumo(1, "Pollo", 0.2, 1)];
  const agotado = capacidadDeReceta([{ insumo_id: 1, cantidad: "0.5" }], insumos);
  assert.equal(agotado.platos, 0);
  assert.equal(agotado.limitante.nombre, "Pollo");
  assert.deepEqual(capacidadDeReceta([], insumos), { platos: null, limitante: null });
  assert.deepEqual(capacidadDeReceta(undefined, insumos), { platos: null, limitante: null });
});
