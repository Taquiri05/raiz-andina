// Regresión de Inventario: los modales deben generar HTML sin ejecutar peticiones a la API.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import React from "react";
import { renderToString } from "react-dom/server";
import { ModalInsumo, ModalDesactivarInsumo, ModalMovimiento } from "@/components/inventario/ModalesInventario";
import { ModalAgregarInsumos } from "@/components/inventario/ModalAgregarInsumos";
import { ModalDesdeCarta } from "@/components/inventario/ModalDesdeCarta";
import { MovimientosInventario } from "@/components/inventario/MovimientosInventario";
import { RecetaProducto } from "@/components/inventario/RecetaProducto";
import { ModalKardex } from "@/components/inventario/ModalKardex";
import { ListaMovimientos } from "@/components/inventario/ListaMovimientos";
import { CampoCosto } from "@/components/inventario/CampoCosto";
import { StaticRouter } from "react-router-dom/server";
import { ErrorBoundary, FallbackError } from "@/components/ui/ErrorBoundary";

const nada = () => {};
const pintar = (Componente, props) => renderToString(React.createElement(
  StaticRouter,
  { location: "/" },
  React.createElement(Componente, { onCerrar: nada, onGuardado: nada, ...props }),
));

const insumo = { id: 1, sede_id: 1, nombre: "Pollo", unidad: "KG", stock_actual: 5, stock_minimo: 1, activo: true, categoria: "Carnes y aves", tiene_movimientos: true };
const sinMov = { ...insumo, id: 2, nombre: "Sal", tiene_movimientos: false };
const insumos = [insumo, sinMov, { ...insumo, id: 3, nombre: "Papa", activo: false }];
const productos = [{ id: 10, nombre: "Arroz con pollo", precio: 20 }];
const movimientos = [
  { id: 1, insumo_id: 1, insumo: "Pollo", unidad: "KG", tipo: "SALIDA_VENTA", cantidad: -2, stock_resultante: 3, pedido_id: 7, pedido_codigo: "RAIZ-ABC123", motivo: "Venta del pedido RAIZ-ABC123", responsable: "Sistema", created_at: "2026-11-17T21:05:00", saldo_valorizado: 7.5 },
  { id: 2, insumo_id: 1, insumo: "Pollo", unidad: "KG", tipo: "ENTRADA", cantidad: 5, stock_resultante: 5, pedido_id: null, motivo: "Reposición manual", responsable: "Ana Pérez", created_at: "2026-11-16T10:00:00", saldo_valorizado: 12.5 },
  { id: 3, insumo_id: 1, insumo: "Pollo", unidad: "KG", tipo: "AJUSTE", cantidad: -1, stock_resultante: 4, pedido_id: null, motivo: "Merma", responsable: "Ana Pérez", created_at: "2026-11-15T10:00:00", saldo_valorizado: null },
];

test("«Nuevo insumo» se dibuja (con insumos registrados y sin ninguno)", () => {
  // El modal de alta no depende de la lista: se prueba igual con los dos contextos que usa la página.
  [insumos, []].forEach((lista) => {
    const html = pintar(ModalInsumo, { sedeId: 1, insumo: null, insumos: lista });
    assert.match(html, /Nuevo insumo/);
    assert.match(html, /name="unidad"/);
    assert.doesNotMatch(html, /data-unidad-bloqueada/);
  });
});

test("«Editar» bloquea la unidad solo si el insumo tiene movimientos", () => {
  const bloqueado = pintar(ModalInsumo, { sedeId: 1, insumo });
  assert.match(bloqueado, /data-unidad-bloqueada/);
  assert.match(bloqueado, /No se puede cambiar la unidad porque ya tiene movimientos/);
  assert.match(bloqueado, /<select[^>]*name="unidad"[^>]*disabled/);
  const libre = pintar(ModalInsumo, { sedeId: 1, insumo: sinMov });
  assert.doesNotMatch(libre, /data-unidad-bloqueada/);
  assert.doesNotMatch(libre, /<select[^>]*name="unidad"[^>]*disabled/);
});

test("Reponer y Ajustar se dibujan", () => {
  ["reponer", "ajustar"].forEach((tipo) => assert.match(pintar(ModalMovimiento, { tipo, insumo }), /Pollo/));
});

test("Desactivar se dibuja con y sin productos", () => {
  assert.ok(pintar(ModalDesactivarInsumo, { insumo, productos }).length > 0);
  assert.ok(pintar(ModalDesactivarInsumo, { insumo: sinMov, productos: [] }).length > 0);
});

test("«Agregar insumos» y «Agregar desde la carta» se dibujan", () => {
  [insumos, []].forEach((lista) => assert.match(pintar(ModalAgregarInsumos, { sedeId: 1, insumos: lista }), /data-agregar-insumos/));
  assert.match(pintar(ModalDesdeCarta, { sedeId: 1 }), /data-desde-carta/);
});

test("«Ver movimientos» y las recetas se dibujan con datos y vacíos", () => {
  const vacio = { items: [], total: 0, pagina: 1, por_pagina: 8, paginas: 1 };
  const filtros = { periodo: "7D", desde: "", hasta: "", tipo: "", insumo_id: "", codigo: "" };
  const resumen = { total: 3, entradas: 1, salidas_venta: 1, ajustes: 1, reversiones: 0, valor_consumido: 12.5 };
  const base = { cargando: false, insumos, filtros, hoyISO: "2026-11-17", onFiltros: nada, onPagina: nada, onExportar: nada, exportando: false, errorExportar: "" };
  [null, vacio].forEach((datos) => assert.ok(pintar(MovimientosInventario, { ...base, datos, resumen: null }).length > 0));
  const datos = { items: movimientos, total: 3, pagina: 1, por_pagina: 8, paginas: 1 };
  const html = pintar(MovimientosInventario, { ...base, datos, resumen });
  assert.match(html, /Exportar a Excel/);
  assert.match(html, /Incluir desactivados/);
  assert.match(html, /Valor consumido \(S\/\)/);
  assert.match(html, />Hoy</);
  assert.match(html, />Ayer</);
  assert.match(html, /href="\/admin\/sede\/pedidos\?pedido=7"[^>]*>RAIZ-ABC123</);
  assert.match(html, /Sistema/);
  assert.match(pintar(MovimientosInventario, { ...base, filtros: { ...filtros, periodo: "PERSONALIZADO", desde: "01/11/2026", hasta: "15/11/2026" }, datos, resumen }), /dd\/mm\/aaaa/);
  assert.ok(renderToString(React.createElement(RecetaProducto, { productos, insumos, onCambio: nada })).length > 0);
  assert.ok(renderToString(React.createElement(RecetaProducto, { productos: [], insumos: [], onCambio: nada })).length > 0);
});

test("el kardex del insumo y el campo de costo se dibujan", () => {
  const html = pintar(ModalKardex, { insumo, sedeId: 1, hoyISO: "2026-11-17" });
  assert.match(html, /Kardex de Pollo/);
  assert.match(html, /Exportar kardex/);
  assert.match(html, /Últimos 30 días/);
  const costo = renderToString(React.createElement(CampoCosto, { valor: "", onCambio: nada }));
  assert.match(costo, /Costo unitario \(S\/\)/);
  assert.match(costo, /placeholder="S\/ 0.00"/);
  const lista = pintar(ListaMovimientos, { items: movimientos, hoyISO: "2026-11-17", mostrarInsumo: false });
  assert.doesNotMatch(lista, /<th[^>]*>Insumo</);
  assert.match(lista, /Saldo después/);
});

test("Reponer, Nuevo insumo y Agregar insumos ofrecen el costo unitario opcional", () => {
  assert.match(pintar(ModalMovimiento, { tipo: "reponer", insumo }), /Costo unitario/);
  assert.doesNotMatch(pintar(ModalMovimiento, { tipo: "ajustar", insumo }), /Costo unitario/);
  assert.match(pintar(ModalInsumo, { sedeId: 1, insumo: null }), /Costo unitario/);
  assert.doesNotMatch(pintar(ModalInsumo, { sedeId: 1, insumo }), /Costo unitario/);
});

test("el ErrorBoundary muestra «Algo salió mal en esta sección» con «Recargar» y se recupera al cambiar de sección", () => {
  const html = renderToString(React.createElement(FallbackError, { onRecargar: nada }));
  assert.match(html, /Algo salió mal en esta sección/);
  assert.match(html, /Recargar/);
  assert.match(html, /role="alert"/);

  const error = new Error("falla de render");
  assert.deepEqual(ErrorBoundary.getDerivedStateFromError(error), { error });
  assert.deepEqual(ErrorBoundary.getDerivedStateFromProps({ resetKey: "/b" }, { error, resetKey: "/a" }), { error: null, resetKey: "/b" });
  assert.equal(ErrorBoundary.getDerivedStateFromProps({ resetKey: "/a" }, { error, resetKey: "/a" }), null);
});

test("el layout de administración de sede envuelve la salida en un ErrorBoundary", () => {
  const fuente = fs.readFileSync(path.join(__dirname, "../", "src/pages/admin/AdminSedeLayout.jsx"), "utf8");
  assert.match(fuente, /<ErrorBoundary[^>]*>\s*<Outlet/);
});
