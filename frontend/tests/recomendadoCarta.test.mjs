// Regresión E2E (fase3-menu-etiquetas-recomendado): el recomendado de hoy SIN foto no entra en el tríptico de la cabecera
// (solo platos con foto) y dejaba de verse. Ahora se dibuja como sección «Recomendado de hoy». Ejecutar con: npm run test:unit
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
let m;

before(async () => {
  const resultado = await build({
    stdin: {
      resolveDir: raiz,
      loader: "jsx",
      contents: `
        export { armarDestacados, recomendadoSinFoto } from "@/components/carta/CartaHero";
      `,
    },
    bundle: true, write: false, platform: "node", format: "cjs", jsx: "automatic",
    alias: { "@": path.join(raiz, "src") },
    loader: { ".js": "jsx", ".png": "dataurl", ".svg": "dataurl" },
    define: { "import.meta.env": "{}", "import.meta.env.DEV": "false", "process.env.NODE_ENV": '"test"' },
    logLevel: "silent",
  });
  const archivo = path.join(os.tmpdir(), `recomendado-${process.pid}.cjs`);
  fs.writeFileSync(archivo, resultado.outputFiles[0].text);
  m = require(archivo);
  fs.rmSync(archivo, { force: true });
});

const CATEGORIAS = [{ id: 1, platillos: [{ id: 1, nombre: "Puca Picante", imagen_url: null, activo: true, disponible: true }] }];

test("un recomendado sin foto no entra en el tríptico y se muestra como sección propia", () => {
  const recomendado = { id: 1, nombre: "Puca Picante", imagen_url: null };
  assert.equal(m.armarDestacados(recomendado, CATEGORIAS).length, 0);
  assert.equal(m.recomendadoSinFoto(recomendado), true);
});

test("un recomendado con foto va en el tríptico y no se repite como sección", () => {
  const recomendado = { id: 1, nombre: "Puca Picante", imagen_url: "https://cdn.test/puca.jpg" };
  assert.deepEqual(m.armarDestacados(recomendado, CATEGORIAS).map((d) => d.tipo), ["recomendado"]);
  assert.equal(m.recomendadoSinFoto(recomendado), false);
});

test("sin recomendado no hay sección", () => {
  assert.equal(m.recomendadoSinFoto(null), false);
  assert.equal(m.recomendadoSinFoto(undefined), false);
});
