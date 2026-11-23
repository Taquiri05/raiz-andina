// Guarda de regresión del bug «el foco salta a la X al escribir en un modal» (P25).
// Ejecutar con: npm run test:unit
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const RAIZ = new URL("../src/", import.meta.url);
const leer = (ruta) => fs.readFileSync(new URL(ruta, RAIZ), "utf8");

function archivos(dir, lista = []) {
  for (const entrada of fs.readdirSync(dir, { withFileTypes: true })) {
    const ruta = path.join(dir, entrada.name);
    if (entrada.isDirectory()) archivos(ruta, lista);
    else if (/\.(jsx?|mjs)$/.test(entrada.name)) lista.push(ruta);
  }
  return lista;
}

test("el efecto del diálogo depende solo de `open` y lee onClose desde una referencia", () => {
  const fuente = leer("hooks/useModalA11y.js");
  // Quita comentarios: lo que cuenta es el código.
  const codigo = fuente.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
  assert.match(codigo, /\}, \[open\]\);/, "las dependencias del efecto deben ser exactamente [open]");
  assert.doesNotMatch(codigo, /\[[^\]]*onClose[^\]]*\]\s*\);/, "onClose no puede ser dependencia del efecto");
  assert.match(codigo, /onCloseRef\.current = onClose/);
  assert.match(codigo, /dialogo\.contains\(document\.activeElement\)/, "el foco inicial no se mueve si ya está dentro del diálogo");
});

test("el componente Modal usa el hook y no maneja el foco por su cuenta", () => {
  const modal = leer("components/admin/AdminCards.jsx");
  assert.match(modal, /useModalA11y\(\{ open, onClose, dialogRef \}\)/);
  assert.doesNotMatch(modal, /\.focus\(\)/, "Modal no debe enfocar elementos fuera del hook");
});

test("ningún efecto de la aplicación reenfoca elementos con `onClose` como dependencia", () => {
  const sospechosos = archivos(fileURLToPath(RAIZ)).filter((ruta) => {
    const texto = fs.readFileSync(ruta, "utf8");
    return /useEffect\([\s\S]*?\.focus\(\)[\s\S]*?\[[^\]]*\bonClose\b[^\]]*\]\)/.test(texto);
  });
  assert.deepEqual(sospechosos, []);
});
