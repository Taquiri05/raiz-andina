// Regresión E2E (fase3-menu-etiquetas-recomendado): el recomendado de hoy SIN foto no entra en el tríptico de la cabecera
import assert from "node:assert/strict";
import { armarDestacados, recomendadoSinFoto } from "@/components/carta/CartaHero";

const CATEGORIAS = [{ id: 1, platillos: [{ id: 1, nombre: "Puca Picante", imagen_url: null, activo: true, disponible: true }] }];

test("un recomendado sin foto no entra en el tríptico y se muestra como sección propia", () => {
  const recomendado = { id: 1, nombre: "Puca Picante", imagen_url: null };
  assert.equal(armarDestacados(recomendado, CATEGORIAS).length, 0);
  assert.equal(recomendadoSinFoto(recomendado), true);
});

test("un recomendado con foto va en el tríptico y no se repite como sección", () => {
  const recomendado = { id: 1, nombre: "Puca Picante", imagen_url: "https://cdn.test/puca.jpg" };
  assert.deepEqual(armarDestacados(recomendado, CATEGORIAS).map((d) => d.tipo), ["recomendado"]);
  assert.equal(recomendadoSinFoto(recomendado), false);
});

test("sin recomendado no hay sección", () => {
  assert.equal(recomendadoSinFoto(null), false);
  assert.equal(recomendadoSinFoto(undefined), false);
});
