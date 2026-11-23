import fs from "node:fs";
import { TIPOS_MOVIMIENTO } from "../src/utils/tiposMovimiento.js";
const css = fs.readFileSync(new URL("../src/index.css", import.meta.url), "utf8");
const valores = Object.fromEntries([
  ...[...css.matchAll(/--ra-([\w-]+):\s*(#[0-9A-Fa-f]{6})/g)].map(([, k, v]) => [k, v]),
  ...[...css.matchAll(/--kds-([\w-]+):\s*(#[0-9A-Fa-f]{6})/g)].map(([, k, v]) => [`kds-${k}`, v]),
]);
const luminancia = (hex) => { const c = [1,3,5].map(i => parseInt(hex.slice(i,i + 2), 16) / 255).map(v => v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
const ratio = (a, b) => { const [x, y] = [luminancia(a), luminancia(b)].sort((m, n) => n - m); return (x + .05) / (y + .05); };
const pares = [
  ["texto", "superficie", 10], ["texto-sobre-fondo", "fondo", 10],
  ["secundario", "superficie", 4.5], ["secundario-sobre-fondo", "fondo", 4.5],
  ["encabezado-tabla", "superficie-tabla", 4.5], ["acento", "superficie", 4.5],
  ["texto", "oro", 4.5], ["linea-campo", "superficie", 3],
  ["kds-texto", "kds-fondo", 4.5], ["kds-texto-suave", "kds-fondo", 4.5],
  ["kds-borde", "kds-tarjeta", 3], ["kds-foco", "kds-superficie", 3],
  ["kds-texto", "acento", 4.5], ["kds-texto", "kds-error", 4.5], ["kds-texto", "kds-exito", 4.5],
  // Variación de las tarjetas de Reportes (sube/baja): texto sobre la superficie de la tarjeta.
  ["exito", "superficie", 4.5], ["error", "superficie", 4.5],
];
let fallo = false;
for (const [frente, fondo, minimo] of pares) { const valor = ratio(valores[frente], valores[fondo]); console.log(`${frente}/${fondo}: ${valor.toFixed(2)}:1 (mínimo ${minimo}:1)`); if (valor < minimo) fallo = true; }
// Etiquetas de tipo de movimiento (Inventario): texto sobre su fondo y borde sobre la superficie.
for (const [tipo, c] of Object.entries(TIPOS_MOVIMIENTO)) {
  for (const [nombre, a, b, minimo] of [[`tipo-${tipo}/texto`, c.texto, c.fondo, 4.5], [`tipo-${tipo}/borde`, c.borde, valores.superficie, 3]]) {
    const valor = ratio(a, b); console.log(`${nombre}: ${valor.toFixed(2)}:1 (mínimo ${minimo}:1)`); if (valor < minimo) fallo = true;
  }
}
if (fallo) process.exit(1);
