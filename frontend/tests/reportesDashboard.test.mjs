// Ejecutar con: npm run test:unit  (runner integrado de Node; el renderizado usa react-dom/server y esbuild, ya instalados).
import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { build } from "esbuild";
import {
  anchoRelativo, escalaEjeY, geometriaGrafico, horasPico, indicesEtiquetasX, rangoRapido, textoTooltip, tramoHoras,
  variacionVisual,
} from "../src/utils/reportesVentas.js";

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const TMP = path.join(RAIZ, "tests", ".tmp-render-reportes");

// ------------------------------------------------------------------ datos
const dias = (n, conVentas = new Set()) =>
  Array.from({ length: n }, (_, i) => ({
    fecha: `2026-10-${String(i + 1).padStart(2, "0")}`,
    cantidad: conVentas.has(i) ? 3 : 0,
    monto: conVentas.has(i) ? "125.50" : "0.00",
  }));
const hora = (h, monto = "0.00", cantidad = 0) => ({ hora: h, monto, cantidad, porcentaje: 0 });
const DATOS = {
  resumen: {
    ventas_netas: "376.50", cantidad_ventas: 9, ticket_promedio: "41.83",
    reembolsos: { cantidad: 1, monto: "20.00" }, cancelados: { cantidad: 2 },
  },
  comparacion: {
    periodo_anterior: { desde: "2026-09-01", hasta: "2026-09-30" },
    ventas_netas: { actual: "376.50", anterior: "300.00", variacion_pct: 25.5, direccion: "sube" },
    cantidad_ventas: { actual: 9, anterior: 12, variacion_pct: -25.0, direccion: "baja" },
    ticket_promedio: { actual: "41.83", anterior: "0.00", variacion_pct: null, direccion: null },
    reembolsos: { actual: "20.00", anterior: "10.00", variacion_pct: 100.0, direccion: "sube" },
    cancelados: { actual: 2, anterior: 4, variacion_pct: -50.0, direccion: "baja" },
  },
  por_dia: dias(30, new Set([2, 9, 20])),
  por_hora: [hora(12, "150.00", 3), hora(19, "226.50", 6)],
  por_modalidad: [
    { modalidad: "DELIVERY", monto: "226.50", cantidad: 5, porcentaje: 60.2 },
    { modalidad: "RECOJO", monto: "150.00", cantidad: 4, porcentaje: 39.8 },
    { modalidad: "EN_MESA", monto: "0.00", cantidad: 0, porcentaje: 0 },
  ],
  por_metodo: [{ metodo: "TARJETA", cantidad: 9, monto: "376.50", porcentaje: 100 }],
  por_producto: [{ producto_id: 1, nombre: "Puca picante", unidades: 12, subtotal: "300.00", porcentaje: 79.7 }],
  por_sede: [
    { sede_id: 1, nombre: "Sede Centro", activa: true, cantidad: 6, monto: "226.50", ticket_promedio: "37.75", porcentaje: 60.2 },
    { sede_id: 2, nombre: "Sede Norte", activa: false, cantidad: 3, monto: "150.00", ticket_promedio: "50.00", porcentaje: 39.8 },
  ],
  rango: { desde: "2026-10-01", hasta: "2026-10-30" },
  generado_en: "2026-10-30T21:05:00",
};
const SIN_VENTAS = {
  ...DATOS,
  resumen: { ...DATOS.resumen, ventas_netas: "0.00", cantidad_ventas: 0, ticket_promedio: "0.00" },
  por_dia: dias(30),
};

// ------------------------------------------------------------------ renderizado real (esbuild + react-dom/server)
let vista;
before(async () => {
  fs.mkdirSync(TMP, { recursive: true });
  const salida = path.join(TMP, "vista.mjs");
  await build({
    stdin: {
      contents: `
        export { GraficoVentasDia } from "@/components/reportes/GraficoVentasDia";
        export { ContenidoReporte } from "@/components/reportes/ContenidoReporte";
        export { EsqueletoReporte } from "@/components/reportes/EsqueletoReporte";
        export { InterruptorInactivos } from "@/components/admin/InterruptorInactivos";
      `,
      resolveDir: RAIZ, loader: "js",
    },
    bundle: true, format: "esm", platform: "node", outfile: salida, jsx: "automatic", logLevel: "silent",
    alias: { "@": path.join(RAIZ, "src") }, loader: { ".js": "jsx" },
    external: ["react", "react-dom", "react/jsx-runtime", "react-dom/server", "lucide-react", "clsx", "tailwind-merge"],
  });
  const [React, { renderToStaticMarkup }, componentes] = await Promise.all([
    import("react"), import("react-dom/server"), import(pathToFileURL(salida).href),
  ]);
  vista = { h: React.createElement, html: (nodo) => renderToStaticMarkup(nodo), ...componentes };
});
after(() => fs.rmSync(TMP, { recursive: true, force: true }));

// ------------------------------------------------------------------ gráfico: sin desplazamiento, eje, tooltip
test("el gráfico se adapta al ancho: sin barra de desplazamiento ni ancho mínimo fijo", () => {
  const html = vista.html(vista.h(vista.GraficoVentasDia, { filas: DATOS.por_dia }));
  assert.doesNotMatch(html, /overflow-x-auto|overflow-x-scroll|min-w-\[|data-scroll-interno/);
  assert.match(html, /overflow-hidden/);
  assert.match(html, /<svg[^>]*viewBox="0 0 640 260"/); // se dibuja al ancho real del contenedor (640 sin medición)
  assert.equal((html.match(/data-barra-dia=/g) || []).length, 30);
});

test("el gráfico lleva eje vertical con 3 a 5 marcas en soles y líneas guía suaves", () => {
  const html = vista.html(vista.h(vista.GraficoVentasDia, { filas: DATOS.por_dia }));
  const marcas = html.match(/data-marca-y/g) || [];
  assert.ok(marcas.length >= 3 && marcas.length <= 5, `marcas: ${marcas.length}`);
  assert.match(html, /S\/\s?0</);
  assert.match(html, /opacity="0\.6"/); // guías suaves; la línea base va a opacidad completa
});

test("con el cursor o el teclado aparece el tooltip con fecha dd/mm/aaaa, monto y pedidos", () => {
  const html = vista.html(vista.h(vista.GraficoVentasDia, { filas: DATOS.por_dia, indiceInicial: 2 }));
  assert.match(html, /data-tooltip-grafico/);
  assert.match(html, /03\/10\/2026/);
  assert.match(html, /S\/\s?125\.50/);
  assert.match(html, /3 pedidos/);
  assert.match(html, /tabindex="0"/); // enfocable con teclado
  const sin = vista.html(vista.h(vista.GraficoVentasDia, { filas: DATOS.por_dia }));
  assert.doesNotMatch(sin, /data-tooltip-grafico/);
});

test("los días sin ventas se dibujan en cero y la tabla equivalente los lista a todos", () => {
  const html = vista.html(vista.h(vista.GraficoVentasDia, { filas: DATOS.por_dia }));
  assert.match(html, /<table class="sr-only"/);
  assert.equal((html.match(/<tr><td>/g) || []).length, 30);
  assert.match(html, /01\/10\/2026<\/td><td>0 pedidos<\/td><td>S\/\s?0\.00/);
  const g = geometriaGrafico(DATOS.por_dia, 640);
  assert.equal(g.barras[0].alto, 0);
  assert.ok(g.barras[2].alto > 0);
});

test("el gráfico es accesible: etiqueta descriptiva, resumen y nombre del grupo", () => {
  const html = vista.html(vista.h(vista.GraficoVentasDia, { filas: DATOS.por_dia }));
  assert.match(html, /role="img"[^>]*aria-label="Gráfico de ventas netas y cantidad de ventas por día"/);
  assert.match(html, /aria-label="Gráfico de ventas netas por día\. Usa las flechas/);
  assert.match(html, /Mayor venta: S\/\s?125\.50 el 03\/10\/2026/);
});

// ------------------------------------------------------------------ estados de carga y vacío
test("el estado de carga muestra esqueletos y ningún gráfico", () => {
  const html = vista.html(vista.h(vista.EsqueletoReporte));
  assert.match(html, /data-esqueleto-reporte/);
  assert.match(html, /aria-busy="true"/);
  assert.match(html, /Calculando reporte de ventas/);
  assert.doesNotMatch(html, /<svg|data-testid="grafico-ventas-por-dia"/);
  assert.ok((html.match(/animate-pulse/g) || []).length >= 5);
});

test("sin ventas se muestra un estado vacío claro y ningún gráfico roto", () => {
  const html = vista.html(vista.h(vista.ContenidoReporte, { datos: SIN_VENTAS, puedeCambiarSede: true }));
  assert.match(html, /No hay ventas en este periodo/);
  assert.doesNotMatch(html, /role="img"|data-testid="grafico-ventas-por-dia"|Ventas por sede|Ventas por hora/);
  assert.match(html, /data-testid="resumen-ventas"/); // las tarjetas se conservan
});

// ------------------------------------------------------------------ secciones y alcance
test("el Súper Admin con todas las sedes ve «Ventas por sede»; con una sede elegida se oculta", () => {
  const todas = vista.html(vista.h(vista.ContenidoReporte, { datos: DATOS, puedeCambiarSede: true }));
  assert.match(todas, /Ventas por sede/);
  assert.match(todas, /Sede Centro/);
  assert.match(todas, /37\.75/);
  assert.match(todas, /60,2 %|60\.2 %/);
  assert.match(todas, /Inactiva/);
  const una = vista.html(vista.h(vista.ContenidoReporte, { datos: DATOS, puedeCambiarSede: true, sedeId: 1 }));
  assert.doesNotMatch(una, /Ventas por sede/);
});

test("el Admin de Sede nunca ve «Ventas por sede»", () => {
  const html = vista.html(vista.h(vista.ContenidoReporte, { datos: { ...DATOS, por_sede: undefined }, puedeCambiarSede: false }));
  assert.doesNotMatch(html, /Ventas por sede/);
  const forzado = vista.html(vista.h(vista.ContenidoReporte, { datos: DATOS, puedeCambiarSede: false }));
  assert.doesNotMatch(forzado, /Ventas por sede/);
});

test("aparecen hora (12 h, Lima), modalidad, productos con % y el selector de orden", () => {
  const html = vista.html(vista.h(vista.ContenidoReporte, { datos: DATOS, puedeCambiarSede: true }));
  assert.match(html, /Ventas por hora del día/);
  assert.match(html, /12:00 p\. m\./);
  assert.match(html, /7:00 p\. m\./);
  assert.match(html, /Horas pico:/);
  assert.match(html, /Ventas por modalidad/);
  assert.match(html, />Delivery</);
  assert.match(html, />En mesa</);
  assert.match(html, /% de las ventas/);
  assert.match(html, /Ordenar por/);
  assert.match(html, /Unidades vendidas/);
  assert.match(html, /Top 10/);
  assert.match(html, /% del total/); // método de pago
});

test("las tarjetas comparan con el periodo anterior con flecha y «Sin datos previos»", () => {
  const html = vista.html(vista.h(vista.ContenidoReporte, { datos: DATOS }));
  assert.match(html, /▲ 25.5 % vs periodo anterior/);
  assert.match(html, /▼ 25 % vs periodo anterior/);
  assert.match(html, /Sin datos previos/);
  assert.match(html, /Periodo anterior de igual duración: 01\/09\/2026 al 30\/09\/2026/);
  assert.match(html, /Subió 25.5 por ciento/); // lectura para lectores de pantalla
});

test("interruptor de inactivos: se dibuja con inactivos y no con cero", () => {
  const con = vista.html(vista.h(vista.InterruptorInactivos, { genero: "f", inactivos: 2, activo: false, onCambiar() {} }));
  assert.match(con, /Ver inactivas \(2\)/);
  assert.match(con, /aria-pressed="false"/);
  assert.equal(vista.html(vista.h(vista.InterruptorInactivos, { genero: "f", inactivos: 0, activo: false, onCambiar() {} })), "");
});

// ------------------------------------------------------------------ lógica pura
test("la escala del eje Y da entre 3 y 5 marcas redondas que cubren el máximo", () => {
  for (const max of [0, 0.4, 1, 7, 30, 99, 125.5, 1480, 25000, 1234567]) {
    const { marcas, tope } = escalaEjeY(max);
    assert.ok(marcas.length >= 3 && marcas.length <= 5, `${max}: ${marcas.length} marcas`);
    assert.equal(marcas[0], 0);
    assert.ok(tope >= max, `${max}: tope ${tope}`);
  }
  assert.deepEqual(escalaEjeY(30).marcas, [0, 10, 20, 30]);
});

test("las etiquetas del eje X no se amontonan y siempre incluyen el primer y el último día", () => {
  for (const [n, ancho] of [[7, 300], [30, 330], [90, 330], [366, 900], [1, 300], [2, 100]]) {
    const idx = indicesEtiquetasX(n, ancho, 56);
    assert.equal(idx[0], 0);
    assert.equal(idx[idx.length - 1], n - 1);
    if (n > 2) {
      const paso = ancho / n;
      for (let i = 1; i < idx.length; i += 1) assert.ok((idx[i] - idx[i - 1]) * paso >= 56 * 0.55, `n=${n}: ${idx}`);
    }
  }
});

test("los accesos rápidos calculan Hoy, Ayer, 7 y 30 días, Este mes y Mes anterior", () => {
  const hoy = "2026-03-10";
  assert.deepEqual(rangoRapido("HOY", hoy), { desde: "2026-03-10", hasta: "2026-03-10" });
  assert.deepEqual(rangoRapido("AYER", hoy), { desde: "2026-03-09", hasta: "2026-03-09" });
  assert.deepEqual(rangoRapido("7D", hoy), { desde: "2026-03-04", hasta: "2026-03-10" });
  assert.deepEqual(rangoRapido("30D", hoy), { desde: "2026-02-09", hasta: "2026-03-10" });
  assert.deepEqual(rangoRapido("MES", hoy), { desde: "2026-03-01", hasta: "2026-03-10" });
  assert.deepEqual(rangoRapido("MES_ANTERIOR", hoy), { desde: "2026-02-01", hasta: "2026-02-28" });
  assert.deepEqual(rangoRapido("MES_ANTERIOR", "2026-01-15"), { desde: "2025-12-01", hasta: "2025-12-31" });
  assert.deepEqual(rangoRapido("AYER", "2026-03-01"), { desde: "2026-02-28", hasta: "2026-02-28" });
});

test("la variación sube/baja con color según convenga y siempre con flecha o texto", () => {
  assert.equal(variacionVisual({ variacion_pct: 12, direccion: "sube" }).tono, "bueno");
  assert.equal(variacionVisual({ variacion_pct: 12, direccion: "sube" }, false).tono, "malo"); // más reembolsos es malo
  assert.equal(variacionVisual({ variacion_pct: -5, direccion: "baja" }, false).tono, "bueno");
  assert.match(variacionVisual({ variacion_pct: 12, direccion: "sube" }).texto, /^▲ 12 % vs periodo anterior$/);
  assert.match(variacionVisual({ variacion_pct: -3.5, direccion: "baja" }).texto, /^▼ 3.5 % vs periodo anterior$/);
  for (const sinBase of [{ variacion_pct: null, direccion: null }, undefined, {}]) {
    assert.equal(variacionVisual(sinBase).texto, "Sin datos previos");
  }
});

test("tooltip, horas pico, tramo horario y barras relativas", () => {
  assert.deepEqual(textoTooltip({ fecha: "2026-10-03", monto: "125.50", cantidad: 1 }), { fecha: "03/10/2026", monto: textoTooltip({ fecha: "2026-10-03", monto: "125.5", cantidad: 1 }).monto, pedidos: "1 pedido" });
  assert.deepEqual(horasPico(DATOS.por_hora, 1), [19]);
  const horas = Array.from({ length: 24 }, (_, h) => hora(h, h === 12 || h === 19 ? "10.00" : "0.00", h === 12 ? 1 : 0));
  const tramo = tramoHoras(horas).map((f) => f.hora);
  assert.equal(tramo[0], 12);
  assert.equal(tramo[tramo.length - 1], 19);
  assert.equal(anchoRelativo(50, 100), 50);
  assert.equal(anchoRelativo(0, 100), 0);
  assert.equal(anchoRelativo(5, 0), 0);
});
