// Guarda de regresión: los modales del Inventario deben DIBUJARSE sin lanzar errores (P30: «Nuevo insumo» dejaba la
// pantalla en blanco porque FormField exige un único hijo). Se empaqueta el código real con esbuild y se renderiza a
// HTML con react-dom/server; los efectos (llamadas a la API) no se ejecutan, así que no hace falta servidor.
// Ejecutar con: npm run test:unit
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
let m; // módulos empaquetados

before(async () => {
  const resultado = await build({
    stdin: {
      resolveDir: raiz,
      loader: "jsx",
      contents: `
        import React from "react";
        import { renderToString } from "react-dom/server";
        export { React, renderToString };
        export { ModalInsumo, ModalDesactivarInsumo, ModalMovimiento } from "@/components/inventario/ModalesInventario";
        export { ModalAgregarInsumos } from "@/components/inventario/ModalAgregarInsumos";
        export { ModalDesdeCarta } from "@/components/inventario/ModalDesdeCarta";
        export { MovimientosInventario } from "@/components/inventario/MovimientosInventario";
        export { RecetaProducto } from "@/components/inventario/RecetaProducto";
        export { ModalKardex } from "@/components/inventario/ModalKardex";
        export { ListaMovimientos } from "@/components/inventario/ListaMovimientos";
        export { CampoCosto } from "@/components/inventario/CampoCosto";
        export { MemoryRouter } from "react-router-dom";
        export { ErrorBoundary, FallbackError } from "@/components/ui/ErrorBoundary";
      `,
    },
    bundle: true,
    write: false,
    platform: "node",
    format: "cjs",
    jsx: "automatic",
    alias: { "@": path.join(raiz, "src") },
    loader: { ".js": "jsx", ".png": "dataurl", ".svg": "dataurl" },
    define: { "import.meta.env": "{}", "import.meta.env.DEV": "false", "process.env.NODE_ENV": '"test"' },
    logLevel: "silent",
  });
  const archivo = path.join(os.tmpdir(), `modales-inventario-${process.pid}.cjs`);
  fs.writeFileSync(archivo, resultado.outputFiles[0].text);
  m = require(archivo);
  fs.rmSync(archivo, { force: true });
});

const nada = () => {};
const pintar = (Componente, props) => m.renderToString(m.React.createElement(m.MemoryRouter, null, m.React.createElement(Componente, { onCerrar: nada, onGuardado: nada, ...props })));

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
    const html = pintar(m.ModalInsumo, { sedeId: 1, insumo: null, insumos: lista });
    assert.match(html, /Nuevo insumo/);
    assert.match(html, /name="unidad"/);
    assert.doesNotMatch(html, /data-unidad-bloqueada/);
  });
});

test("«Editar» bloquea la unidad solo si el insumo tiene movimientos", () => {
  const bloqueado = pintar(m.ModalInsumo, { sedeId: 1, insumo });
  assert.match(bloqueado, /data-unidad-bloqueada/);
  assert.match(bloqueado, /No se puede cambiar la unidad porque ya tiene movimientos/);
  assert.match(bloqueado, /<select[^>]*name="unidad"[^>]*disabled/);
  const libre = pintar(m.ModalInsumo, { sedeId: 1, insumo: sinMov });
  assert.doesNotMatch(libre, /data-unidad-bloqueada/);
  assert.doesNotMatch(libre, /<select[^>]*name="unidad"[^>]*disabled/);
});

test("Reponer y Ajustar se dibujan", () => {
  ["reponer", "ajustar"].forEach((tipo) => assert.match(pintar(m.ModalMovimiento, { tipo, insumo }), /Pollo/));
});

test("Desactivar se dibuja con y sin productos", () => {
  assert.ok(pintar(m.ModalDesactivarInsumo, { insumo, productos }).length > 0);
  assert.ok(pintar(m.ModalDesactivarInsumo, { insumo: sinMov, productos: [] }).length > 0);
});

test("«Agregar insumos» y «Agregar desde la carta» se dibujan", () => {
  [insumos, []].forEach((lista) => assert.match(pintar(m.ModalAgregarInsumos, { sedeId: 1, insumos: lista }), /data-agregar-insumos/));
  assert.match(pintar(m.ModalDesdeCarta, { sedeId: 1 }), /data-desde-carta/);
});

test("«Ver movimientos» y las recetas se dibujan con datos y vacíos", () => {
  const vacio = { items: [], total: 0, pagina: 1, por_pagina: 8, paginas: 1 };
  const filtros = { periodo: "7D", desde: "", hasta: "", tipo: "", insumo_id: "", codigo: "" };
  const resumen = { total: 3, entradas: 1, salidas_venta: 1, ajustes: 1, reversiones: 0, valor_consumido: 12.5 };
  const base = { cargando: false, insumos, filtros, hoyISO: "2026-11-17", onFiltros: nada, onPagina: nada, onExportar: nada, exportando: false, errorExportar: "" };
  [null, vacio].forEach((datos) => assert.ok(pintar(m.MovimientosInventario, { ...base, datos, resumen: null }).length > 0));
  const datos = { items: movimientos, total: 3, pagina: 1, por_pagina: 8, paginas: 1 };
  const html = pintar(m.MovimientosInventario, { ...base, datos, resumen });
  assert.match(html, /Exportar a Excel/);
  assert.match(html, /Incluir desactivados/);
  assert.match(html, /Valor consumido \(S\/\)/);
  assert.match(html, />Hoy</);
  assert.match(html, />Ayer</);
  assert.match(html, /href="\/admin\/sede\/pedidos\?pedido=7"[^>]*>RAIZ-ABC123</);
  assert.match(html, /Sistema/);
  assert.match(pintar(m.MovimientosInventario, { ...base, filtros: { ...filtros, periodo: "PERSONALIZADO", desde: "01/11/2026", hasta: "15/11/2026" }, datos, resumen }), /dd\/mm\/aaaa/);
  assert.ok(m.renderToString(m.React.createElement(m.RecetaProducto, { productos, insumos, onCambio: nada })).length > 0);
  assert.ok(m.renderToString(m.React.createElement(m.RecetaProducto, { productos: [], insumos: [], onCambio: nada })).length > 0);
});

test("el kardex del insumo y el campo de costo se dibujan", () => {
  const html = pintar(m.ModalKardex, { insumo, sedeId: 1, hoyISO: "2026-11-17" });
  assert.match(html, /Kardex de Pollo/);
  assert.match(html, /Exportar kardex/);
  assert.match(html, /Últimos 30 días/);
  const costo = m.renderToString(m.React.createElement(m.CampoCosto, { valor: "", onCambio: nada }));
  assert.match(costo, /Costo unitario \(S\/\)/);
  assert.match(costo, /placeholder="S\/ 0.00"/);
  const lista = pintar(m.ListaMovimientos, { items: movimientos, hoyISO: "2026-11-17", mostrarInsumo: false });
  assert.doesNotMatch(lista, /<th[^>]*>Insumo</);
  assert.match(lista, /Saldo después/);
});

test("Reponer, Nuevo insumo y Agregar insumos ofrecen el costo unitario opcional", () => {
  assert.match(pintar(m.ModalMovimiento, { tipo: "reponer", insumo }), /Costo unitario/);
  assert.doesNotMatch(pintar(m.ModalMovimiento, { tipo: "ajustar", insumo }), /Costo unitario/);
  assert.match(pintar(m.ModalInsumo, { sedeId: 1, insumo: null }), /Costo unitario/);
  assert.doesNotMatch(pintar(m.ModalInsumo, { sedeId: 1, insumo }), /Costo unitario/);
});

test("el ErrorBoundary muestra «Algo salió mal en esta sección» con «Recargar» y se recupera al cambiar de sección", () => {
  const html = m.renderToString(m.React.createElement(m.FallbackError, { onRecargar: nada }));
  assert.match(html, /Algo salió mal en esta sección/);
  assert.match(html, /Recargar/);
  assert.match(html, /role="alert"/);

  const error = new Error("falla de render");
  assert.deepEqual(m.ErrorBoundary.getDerivedStateFromError(error), { error });
  assert.deepEqual(m.ErrorBoundary.getDerivedStateFromProps({ resetKey: "/b" }, { error, resetKey: "/a" }), { error: null, resetKey: "/b" });
  assert.equal(m.ErrorBoundary.getDerivedStateFromProps({ resetKey: "/a" }, { error, resetKey: "/a" }), null);
});

test("el layout de administración de sede envuelve la salida en un ErrorBoundary", () => {
  const fuente = fs.readFileSync(path.join(raiz, "src/pages/admin/AdminSedeLayout.jsx"), "utf8");
  assert.match(fuente, /<ErrorBoundary[^>]*>\s*<Outlet/);
});
