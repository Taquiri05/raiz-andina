// Ejecutar con: npm run test:unit
import test from "node:test";
import assert from "node:assert/strict";
import { avisosVigentes, mesasConPedidoListo } from "../src/utils/avisosSalon.js";

const AVISO = { pedido_id: 10, codigo: "RAIZ-AAAAAA", mesa_id: 1, mozo_id: 5 };
const mesa = (extra = {}) => ({ id: 1, numero: 3, estado: "OCUPADA", cuenta: { id: 100, mozo_id: 5, total: 40 }, ...extra });
const cuenta = (estadoPedido) => ({ id: 100, mesa_id: 1, pedidos: [{ id: 10, estado: estadoPedido }, { id: 11, estado: "ENTREGADO" }] });

test("un pedido Listo de una mesa ocupada mantiene su aviso, la etiqueta y el contador", () => {
  const mesas = [mesa()];
  const cuentas = [cuenta("LISTO")];
  assert.deepEqual(avisosVigentes([AVISO], mesas, cuentas), [AVISO]);
  assert.deepEqual([...mesasConPedidoListo([AVISO], mesas, cuentas)], [1]);
});

test("al cerrar la cuenta (mesa Libre, sin cuenta) desaparecen el banner, la etiqueta y el contador", () => {
  const mesas = [mesa({ estado: "LIBRE", cuenta: null })];
  assert.deepEqual(avisosVigentes([AVISO], mesas, []), []);
  assert.equal(mesasConPedidoListo([AVISO], mesas, []).size, 0);
});

test("una mesa Libre no conserva avisos aunque los datos de la cuenta lleguen atrasados", () => {
  const mesas = [mesa({ estado: "LIBRE" })];
  assert.deepEqual(avisosVigentes([AVISO], mesas, [cuenta("LISTO")]), []);
  assert.equal(mesasConPedidoListo([AVISO], mesas, [cuenta("LISTO")]).size, 0);
});

test("al marcar entregado el pedido, su aviso desaparece", () => {
  const mesas = [mesa()];
  const cuentas = [cuenta("ENTREGADO")];
  assert.deepEqual(avisosVigentes([AVISO], mesas, cuentas), []);
  assert.equal(mesasConPedidoListo([AVISO], mesas, cuentas).size, 0);
});

test("al cancelarse el pedido, su aviso desaparece", () => {
  const cuentas = [cuenta("CANCELADO")];
  assert.deepEqual(avisosVigentes([AVISO], [mesa()], cuentas), []);
});

test("un aviso de otro pedido o de una mesa que ya no existe no sobrevive", () => {
  const mesas = [mesa()];
  const cuentas = [cuenta("LISTO")];
  assert.deepEqual(avisosVigentes([{ ...AVISO, pedido_id: 99 }], mesas, cuentas), []);
  assert.deepEqual(avisosVigentes([{ ...AVISO, mesa_id: 77 }], mesas, cuentas), []);
});

test("el contador cuenta mesas, no avisos, y otras mesas con pedido Listo siguen contando", () => {
  const mesas = [mesa(), mesa({ id: 2, numero: 4, cuenta: { id: 200, mozo_id: 5, total: 10 } }), mesa({ id: 3, numero: 5, estado: "LIBRE", cuenta: null })];
  const cuentas = [
    cuenta("LISTO"),
    { id: 200, mesa_id: 2, pedidos: [{ id: 20, estado: "LISTO" }] },
  ];
  const avisos = [AVISO, { ...AVISO, pedido_id: 11 }]; // el segundo ya está entregado
  assert.deepEqual([...mesasConPedidoListo(avisos, mesas, cuentas)].sort(), [1, 2]);
  assert.equal(avisosVigentes(avisos, mesas, cuentas).length, 1);
});

test("sin datos no falla", () => {
  assert.deepEqual(avisosVigentes(undefined, undefined, undefined), []);
  assert.equal(mesasConPedidoListo(undefined, undefined, undefined).size, 0);
});
