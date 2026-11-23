// Ejecutar con: npm run test:unit  (runner integrado de Node, sin dependencias nuevas).
import test from "node:test";
import assert from "node:assert/strict";
import { etiquetaInterruptor, separarInactivos } from "../src/utils/inactivos.js";
import { desglosePedido } from "../src/utils/desglosePedido.js";
import { resumenPuntos } from "../src/utils/puntosFidelizacion.js";

const cupones = [
  { id: 1, activo: true },
  { id: 2, activo: false },
  { id: 3, activo: true },
  { id: 4, activo: false },
];

test("con inactivos: se ocultan por defecto, el interruptor cuenta cuántos hay y al activarlo se ven todos", () => {
  const oculto = separarInactivos(cupones, (c) => c.activo, false);
  assert.deepEqual(oculto.visibles.map((c) => c.id), [1, 3]);
  assert.equal(oculto.inactivos, 2);
  assert.equal(oculto.hayInactivos, true);
  assert.equal(etiquetaInterruptor("m", oculto.inactivos), "Ver inactivos (2)");
  assert.deepEqual(separarInactivos(cupones, (c) => c.activo, true).visibles.map((c) => c.id), [1, 2, 3, 4]);
});

test("las sedes usan el femenino: «Ver inactivas (1)»", () => {
  const sedes = [{ activa: true }, { activa: false }];
  const r = separarInactivos(sedes, (s) => s.activa, false);
  assert.equal(r.visibles.length, 1);
  assert.equal(etiquetaInterruptor("f", r.inactivos), "Ver inactivas (1)");
});

test("sin inactivos no hay interruptor y la lista queda completa (también con lista vacía o nula)", () => {
  const todos = [{ activo: true }, { activo: true }];
  const r = separarInactivos(todos, (c) => c.activo, false);
  assert.equal(r.hayInactivos, false);
  assert.equal(r.inactivos, 0);
  assert.equal(r.visibles.length, 2);
  assert.equal(separarInactivos([], (c) => c.activo, false).hayInactivos, false);
  assert.deepEqual(separarInactivos(null, (c) => c.activo, false).visibles, []);
});

test("el seguimiento con cupón muestra subtotal y descuento con el código del cupón", () => {
  const filas = desglosePedido({ subtotal: 38.5, descuento: 10, costo_delivery: 0, total: 28.5, cupon_codigo: "CPK7M2Q9XA" });
  assert.deepEqual(filas.map((f) => f.clave), ["subtotal", "descuento"]);
  assert.equal(filas[1].etiqueta, "Descuento (cupón CPK7M2Q9XA)");
  assert.equal(filas[1].negativo, true);
  assert.equal(filas[1].monto, 10);
});

test("el seguimiento incluye el delivery cuando lo hay y no inventa el código si falta", () => {
  const filas = desglosePedido({ subtotal: 40, descuento: 5, costo_delivery: 4, total: 39 });
  assert.deepEqual(filas.map((f) => f.clave), ["subtotal", "descuento", "delivery"]);
  assert.equal(filas[1].etiqueta, "Descuento");
});

test("el seguimiento sin cupón no muestra desglose", () => {
  assert.equal(desglosePedido({ subtotal: 38.5, descuento: 0, total: 38.5, cupon_codigo: null }), null);
  assert.equal(desglosePedido({ subtotal: 38.5, total: 38.5 }), null);
  assert.equal(desglosePedido(null), null);
});

test("Mis puntos separa el saldo disponible de los acumulados y la barra usa los acumulados", () => {
  const cuenta = { saldo_puntos: 40, puntos_12_meses: 300, siguiente_nivel: "ORO", umbral_siguiente: 1000, puntos_faltantes: 700 };
  const r = resumenPuntos(cuenta);
  assert.equal(r.saldo, 40);
  assert.equal(r.acumulados, 300);
  assert.notEqual(r.saldo, r.acumulados);
  assert.equal(r.hayBarra, true);
  assert.equal(r.porcentaje, 30); // 300 / 1000, no 40 / 1000
  assert.equal(r.faltantes, 700);
});

test("en el nivel máximo no hay barra hacia otro nivel", () => {
  const r = resumenPuntos({ saldo_puntos: 90, puntos_12_meses: 2000, siguiente_nivel: null, umbral_siguiente: null });
  assert.equal(r.hayBarra, false);
  assert.equal(r.porcentaje, 100);
});

test("una cuenta vacía no produce NaN", () => {
  const r = resumenPuntos(undefined);
  assert.deepEqual([r.saldo, r.acumulados, r.hayBarra], [0, 0, false]);
});
