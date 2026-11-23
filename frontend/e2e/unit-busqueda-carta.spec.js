// =============================================================================
// e2e/unit-busqueda-carta.spec.js
// Pruebas unitarias de la búsqueda y los filtros de la carta (src/utils/busqueda.js, HU-12). El proyecto no tiene
// Vitest/Jest, así que corren en el propio ejecutor de Playwright (sin navegador).
// =============================================================================
import { test, expect } from "@playwright/test";
import { FILTROS_VACIOS, contarPlatillos, filtrarCarta, hayFiltrosActivos, normalizarTexto } from "../src/utils/busqueda.js";

const CARTA = [
  {
    id: 1, nombre: "Platos Criollos", platillos: [
      { id: 10, nombre: "Tallarín Saltado", precio: 12, etiquetas: ["PICANTE"], disponible: true },
      { id: 11, nombre: "Puca Picante", precio: 18, etiquetas: ["MAS_VENDIDO", "PICANTE"], disponible: true },
      { id: 12, nombre: "Mondongo Ayacuchano", precio: 22, etiquetas: [], disponible: false },
    ],
  },
  { id: 2, nombre: "Bebidas", platillos: [{ id: 20, nombre: "Chicha Morada", precio: 8, etiquetas: ["NUEVO"], disponible: true }] },
  { id: 3, nombre: "Postres", platillos: [] },
];
const ids = (carta) => carta.flatMap((c) => c.platillos.map((p) => p.id));
const con = (cambios) => ({ ...FILTROS_VACIOS, ...cambios });

test.describe("normalizarTexto", () => {
  for (const [entrada, esperado] of [
    ["Tallarín", "tallarin"], ["TALLARÍN", "tallarin"], ["  tallarin  ", "tallarin"], ["Ají  de   Gallina", "aji de gallina"],
    ["Piña", "pina"], ["ÜÑÓ", "uno"], ["", ""], [null, ""], [undefined, ""],
  ]) {
    test(`«${entrada}» -> «${esperado}»`, () => expect(normalizarTexto(entrada)).toBe(esperado));
  }
});

test.describe("filtrarCarta", () => {
  test("CA1: «tallarin» (sin tilde, en minúsculas) encuentra «Tallarín»", () => {
    expect(ids(filtrarCarta(CARTA, con({ texto: "tallarin" })))).toEqual([10]);
    expect(ids(filtrarCarta(CARTA, con({ texto: "TALLARÍN" })))).toEqual([10]);
    expect(ids(filtrarCarta(CARTA, con({ texto: "CHICHA" })))).toEqual([20]);
    expect(ids(filtrarCarta(CARTA, con({ texto: "ico" })))).toEqual([]); // ninguna coincidencia: lista vacía
  });

  test("sin filtros devuelve todo lo que tiene platillos", () => {
    expect(ids(filtrarCarta(CARTA, FILTROS_VACIOS))).toEqual([10, 11, 12, 20]);
    expect(filtrarCarta(CARTA, FILTROS_VACIOS).map((c) => c.id)).toEqual([1, 2]); // la categoría vacía no aparece
  });

  test("categoría, rango de precio y etiqueta funcionan por separado", () => {
    expect(ids(filtrarCarta(CARTA, con({ categoriaId: "2" })))).toEqual([20]);
    expect(ids(filtrarCarta(CARTA, con({ precioMin: "15" })))).toEqual([11, 12]);
    expect(ids(filtrarCarta(CARTA, con({ precioMax: "12" })))).toEqual([10, 20]);
    expect(ids(filtrarCarta(CARTA, con({ precioMin: "10", precioMax: "18" })))).toEqual([10, 11]);
    expect(ids(filtrarCarta(CARTA, con({ etiqueta: "PICANTE" })))).toEqual([10, 11]);
  });

  test("CA2: los filtros se combinan y el resultado cumple TODOS a la vez", () => {
    expect(ids(filtrarCarta(CARTA, con({ etiqueta: "PICANTE", precioMax: "15" })))).toEqual([10]);
    expect(ids(filtrarCarta(CARTA, con({ texto: "p", etiqueta: "PICANTE", categoriaId: "1", precioMin: "15" })))).toEqual([11]);
    expect(ids(filtrarCarta(CARTA, con({ etiqueta: "NUEVO", categoriaId: "1" })))).toEqual([]);
  });

  test("el precio acepta coma decimal y valores vacíos o inválidos se ignoran", () => {
    expect(ids(filtrarCarta(CARTA, con({ precioMin: "17,5" })))).toEqual([11, 12]);
    expect(ids(filtrarCarta(CARTA, con({ precioMin: "abc" })))).toEqual([10, 11, 12, 20]);
  });

  test("el agotado no se oculta (se muestra atenuado)", () => {
    expect(ids(filtrarCarta(CARTA, con({ texto: "mondongo" })))).toEqual([12]);
  });

  test("solo favoritos", () => {
    expect(ids(filtrarCarta(CARTA, con({ soloFavoritos: true }), new Set([11, 20])))).toEqual([11, 20]);
    expect(ids(filtrarCarta(CARTA, con({ soloFavoritos: true, etiqueta: "PICANTE" }), new Set([11, 20])))).toEqual([11]);
    expect(ids(filtrarCarta(CARTA, con({ soloFavoritos: true }), new Set()))).toEqual([]);
  });

  test("estado vacío y limpiar", () => {
    expect(filtrarCarta(CARTA, con({ texto: "zzz" }))).toEqual([]);
    expect(contarPlatillos(filtrarCarta(CARTA, FILTROS_VACIOS))).toBe(4);
  });

  test("hayFiltrosActivos", () => {
    expect(hayFiltrosActivos(FILTROS_VACIOS)).toBe(false);
    expect(hayFiltrosActivos(con({ texto: "  " }))).toBe(false);
    for (const cambio of [{ texto: "a" }, { categoriaId: "1" }, { precioMin: "0" }, { precioMax: "5" }, { etiqueta: "NUEVO" }, { soloFavoritos: true }]) {
      expect(hayFiltrosActivos(con(cambio))).toBe(true);
    }
  });

  test("no muta la carta original", () => {
    const copia = JSON.stringify(CARTA);
    filtrarCarta(CARTA, con({ texto: "tallarin" }));
    expect(JSON.stringify(CARTA)).toBe(copia);
  });
});
