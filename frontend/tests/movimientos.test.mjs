// Ejecutar con: npm run test:unit
import test from "node:test";
import assert from "node:assert/strict";
import {
  agruparPorDia,
  etiquetaDia,
  parametrosKardex,
  parametrosMovimientos,
  parsearFechaPeruana,
  partesMotivo,
  rangoDePeriodo,
  sumarDias,
  tarjetasResumen,
  validarRangoPersonalizado,
} from "../src/utils/movimientos.js";
import { costoParaApi, errorCosto, formatearSoles } from "../src/utils/costos.js";

const HOY = "2026-11-17";

test("los periodos se calculan sobre hoy en Lima, hoy incluido", () => {
  assert.deepEqual(rangoDePeriodo("HOY", HOY), { desde: HOY, hasta: HOY });
  assert.deepEqual(rangoDePeriodo("7D", HOY), { desde: "2026-11-11", hasta: HOY });
  assert.deepEqual(rangoDePeriodo("30D", HOY), { desde: "2026-10-19", hasta: HOY });
  assert.deepEqual(rangoDePeriodo("MES", HOY), { desde: "2026-11-01", hasta: HOY });
  assert.equal(sumarDias("2026-03-01", -1), "2026-02-28");
});

test("el periodo personalizado usa dd/mm/aaaa y rechaza fechas inventadas, invertidas, futuras o de más de 366 días", () => {
  assert.equal(parsearFechaPeruana("15/11/2026"), "2026-11-15");
  assert.equal(parsearFechaPeruana("31/02/2026"), null);
  assert.equal(parsearFechaPeruana("2026-11-15"), null);
  assert.deepEqual(rangoDePeriodo("PERSONALIZADO", HOY, { desde: "01/11/2026", hasta: "15/11/2026" }), { desde: "2026-11-01", hasta: "2026-11-15" });
  assert.equal(rangoDePeriodo("PERSONALIZADO", HOY, { desde: "01/11/2026", hasta: "" }), null);
  assert.ok(validarRangoPersonalizado({ desde: "10/11/2026", hasta: "01/11/2026" }, HOY).hasta);
  assert.ok(validarRangoPersonalizado({ desde: "01/11/2026", hasta: "20/11/2026" }, HOY).hasta);
  assert.ok(validarRangoPersonalizado({ desde: "01/01/2025", hasta: "17/11/2026" }, HOY).hasta);
  assert.deepEqual(validarRangoPersonalizado({ desde: "01/11/2026", hasta: "15/11/2026" }, HOY), {});
});

test("los filtros se traducen a parámetros de la API y del Excel", () => {
  const filtros = { periodo: "7D", desde: "", hasta: "", tipo: "ENTRADA", insumo_id: "4", codigo: " RAIZ-1 " };
  assert.deepEqual(parametrosMovimientos(filtros, HOY), { fecha_desde: "2026-11-11", fecha_hasta: HOY, tipo: "ENTRADA", insumo_id: "4", codigo: "RAIZ-1" });
  assert.deepEqual(parametrosKardex(filtros, HOY), { desde: "2026-11-11", hasta: HOY, tipo: "ENTRADA", insumo_id: "4" });
  assert.equal(parametrosKardex({ ...filtros, periodo: "PERSONALIZADO" }, HOY), null);
  assert.equal(parametrosKardex(filtros, HOY).incluir_desactivados, undefined);
  assert.equal(parametrosKardex(filtros, HOY, true).incluir_desactivados, true);
});

test("los movimientos se agrupan por día con «Hoy», «Ayer» y fecha dd/mm/aaaa", () => {
  const items = [
    { id: 1, created_at: "2026-11-17T09:30:00" },
    { id: 2, created_at: "2026-11-17T08:00:00" },
    { id: 3, created_at: "2026-11-16T20:15:00" },
    { id: 4, created_at: "2026-11-15T10:00:00" },
  ];
  const grupos = agruparPorDia(items, HOY);
  assert.deepEqual(grupos.map((g) => [g.etiqueta, g.items.map((m) => m.id)]), [["Hoy", [1, 2]], ["Ayer", [3]], ["15/11/2026", [4]]]);
  assert.equal(etiquetaDia("2026-11-16", HOY), "Ayer");
});

test("el código de pedido del motivo se vuelve enlace y, si falta, se agrega al final", () => {
  const base = { pedido_id: 9, pedido_codigo: "RAIZ-ABC123" };
  assert.deepEqual(partesMotivo({ ...base, motivo: "Venta del pedido RAIZ-ABC123" }), [{ texto: "Venta del pedido " }, { codigo: "RAIZ-ABC123", pedidoId: 9 }]);
  assert.deepEqual(partesMotivo({ ...base, motivo: "Cancelación" }), [{ texto: "Cancelación · " }, { codigo: "RAIZ-ABC123", pedidoId: 9 }]);
  assert.deepEqual(partesMotivo({ pedido_id: null, motivo: "Merma" }), [{ texto: "Merma" }]);
  assert.deepEqual(partesMotivo({ pedido_id: null, motivo: null }), [{ texto: "—" }]);
});

test("el resumen solo muestra «Valor consumido» cuando hay costos", () => {
  const sin = tarjetasResumen({ entradas: 2, salidas_venta: 1, ajustes: 0, reversiones: 0, valor_consumido: null });
  assert.deepEqual(sin.map((t) => t.etiqueta), ["Entradas", "Salidas por venta", "Ajustes", "Reversiones"]);
  const con = tarjetasResumen({ entradas: 2, salidas_venta: 1, ajustes: 0, reversiones: 0, valor_consumido: 14.46 });
  assert.equal(con[4].etiqueta, "Valor consumido (S/)");
  assert.deepEqual(tarjetasResumen(null), []);
});

test("el costo unitario es opcional, no negativo y se muestra como S/ 0.00", () => {
  assert.equal(errorCosto(""), "");
  assert.equal(errorCosto("12.50"), "");
  assert.ok(errorCosto("-1"));
  assert.ok(errorCosto("abc"));
  assert.equal(costoParaApi("  "), undefined);
  assert.equal(costoParaApi(" 8.5 "), "8.5");
  assert.equal(formatearSoles(1234.5), "S/ 1,234.50");
  assert.match(formatearSoles(12.5), /^S\/ 12\.50$/);
  assert.equal(formatearSoles(null), "—");
});
