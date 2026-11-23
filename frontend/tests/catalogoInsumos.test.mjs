// Ejecutar con: npm run test:unit
import test from "node:test";
import assert from "node:assert/strict";
import {
  FILTRO_SIN_CATEGORIA,
  agruparPorCategoria,
  aplicarATodosCategoria,
  armarCuerpoLote,
  filtrarCatalogo,
  filtrarPorCategoria,
  mensajeResultadoLote,
  normalizarNombre,
  pareceCategoriaPreparada,
  validarLote,
} from "../src/utils/catalogoInsumos.js";

const catalogo = [
  { nombre: "Carnes y aves", items: [{ nombre: "Pollo", unidad: "KG" }, { nombre: "Cuy", unidad: "UNIDAD" }] },
  { nombre: "Verduras y tubérculos", items: [{ nombre: "Ají amarillo", unidad: "KG" }, { nombre: "Papa", unidad: "KG" }] },
];

test("normalizar ignora tildes, mayúsculas y espacios repetidos", () => {
  assert.equal(normalizarNombre("  Ají   AMARILLO "), "aji amarillo");
  assert.equal(normalizarNombre("Pollo"), normalizarNombre("pollo"));
  assert.equal(normalizarNombre(null), "");
});

test("el buscador filtra el catálogo sin tildes y descarta categorías vacías", () => {
  assert.deepEqual(filtrarCatalogo(catalogo, "AJI").map((c) => c.nombre), ["Verduras y tubérculos"]);
  assert.deepEqual(filtrarCatalogo(catalogo, "aji")[0].items.map((i) => i.nombre), ["Ají amarillo"]);
  assert.equal(filtrarCatalogo(catalogo, "").length, 2);
  assert.equal(filtrarCatalogo(catalogo, "zzz").length, 0);
});

test("«Aplicar a todos» por categoría rellena stock y mínimo sin pisar con campos vacíos", () => {
  const base = { a: { stock: "3", minimo: "" } };
  assert.deepEqual(aplicarATodosCategoria(base, ["a", "b"], { stock: "10", minimo: "" }), { a: { stock: "10", minimo: "" }, b: { stock: "10", minimo: "" } });
  assert.deepEqual(aplicarATodosCategoria(base, ["a"], { stock: "", minimo: "2" }).a, { stock: "3", minimo: "2" });
});

test("valida duplicados normalizados contra la sede y dentro de la lista, y cantidades", () => {
  const insumos = [{ nombre: "Pollo" }];
  const filas = [
    { clave: "1", nombre: "pollo", stock: "1", minimo: "0" },
    { clave: "2", nombre: "Papa", stock: "0", minimo: "0" },
    { clave: "3", nombre: " PAPA ", stock: "1", minimo: "1" },
    { clave: "4", nombre: "Sal", stock: "-1", minimo: "" },
  ];
  const e = validarLote(filas, insumos);
  assert.ok(e["1"].nombre.includes("Ya registrado"));
  assert.equal(e["2"], undefined);
  assert.ok(e["3"].nombre.includes("repetido"));
  assert.ok(e["4"].stock && e["4"].minimo && !e["4"].nombre);
});

test("el cuerpo del lote lleva unidad, categoría opcional y cantidades como texto", () => {
  const cuerpo = armarCuerpoLote([{ nombre: "  Ají   panca ", unidad: "KG", categoria: "Verduras y tubérculos", stock: " 4 ", minimo: "1" }, { nombre: "Otro", unidad: "L", stock: "0", minimo: "0" }], 7);
  assert.deepEqual(cuerpo, {
    items: [
      { nombre: "Ají panca", unidad: "KG", categoria: "Verduras y tubérculos", stock_actual: "4", stock_minimo: "1" },
      { nombre: "Otro", unidad: "L", stock_actual: "0", stock_minimo: "0" },
    ],
    sede_id: 7,
  });
  assert.equal(mensajeResultadoLote(8), "Se crearon 8 insumos.");
  assert.equal(mensajeResultadoLote(1), "Se creó 1 insumo.");
});

test("agrupa y filtra por categoría dejando «Sin categoría» al final", () => {
  const lista = [{ id: 1, categoria: null }, { id: 2, categoria: "Bebidas" }, { id: 3, categoria: "Carnes y aves" }, { id: 4 }];
  assert.deepEqual(agruparPorCategoria(lista).map((g) => [g.categoria, g.insumos.length]), [["Bebidas", 1], ["Carnes y aves", 1], ["Sin categoría", 2]]);
  assert.deepEqual(filtrarPorCategoria(lista, FILTRO_SIN_CATEGORIA).map((i) => i.id), [1, 4]);
  assert.deepEqual(filtrarPorCategoria(lista, "Bebidas").map((i) => i.id), [2]);
  assert.equal(filtrarPorCategoria(lista).length, 4);
});

test("avisa cuando la categoría parece de platos preparados", () => {
  assert.equal(pareceCategoriaPreparada("Bebidas"), false);
  assert.equal(pareceCategoriaPreparada("Gaseosas y aguas"), false);
  assert.equal(pareceCategoriaPreparada("Pollos a la brasa"), true);
  assert.equal(pareceCategoriaPreparada("Platos de fondo"), true);
});
