// =============================================================================
// e2e/fase3-menu-buscador.spec.js
// Buscador y filtros de la carta (HU-12, Paso 26c) y usabilidad de la carta a 360 px / con «reducir movimiento»
// (HU-17 CA2). Backend y frontend reales. Usa la sede FIJA del menú (D9): no crea pedidos ni sedes nuevas, y la deja
// desactivada al terminar. El filtrado es del lado del cliente: no vuelve a llamar al servidor.
// =============================================================================
import { test, expect } from "@playwright/test";
import { desactivarSedePorNombre } from "./helpers";
import { NOMBRE_SEDE, abrirCartaDeLaSedeDePrueba, prepararEscenario, PRODUCTO_COMPRADO, PRODUCTO_NO_COMPRADO } from "./menu-sede-fija";

const TALLARIN = "Tallarín Saltado E2E";
const AJI = "Ají de Gallina E2E";

test.describe("Buscador y filtros de la carta (HU-12)", () => {
  test.beforeEach(async ({ request }) => {
    await prepararEscenario(request, [
      { nombre: TALLARIN, precio: 12, categoria: 1, etiquetas: ["PICANTE"] },
      { nombre: AJI, precio: 25, categoria: 1, etiquetas: [] },
    ]);
  });
  test.afterEach(async ({ request }) => {
    await desactivarSedePorNombre(request, NOMBRE_SEDE);
  });

  const tarjeta = (page, nombre) => page.locator("[data-disponible]", { hasText: nombre });

  test("CA1: «tallarin» (sin tilde ni mayúscula) encuentra «Tallarín» sin llamar de nuevo al servidor", async ({ page }) => {
    await abrirCartaDeLaSedeDePrueba(page);
    await expect(tarjeta(page, TALLARIN)).toBeVisible();
    const llamadas = [];
    page.on("request", (r) => {
      if (r.url().includes("/api/")) llamadas.push(r.url());
    });
    await page.getByLabel("Buscar plato por nombre").fill("tallarin");
    await expect(tarjeta(page, TALLARIN)).toBeVisible();
    await expect(tarjeta(page, AJI)).toHaveCount(0);
    await expect(tarjeta(page, PRODUCTO_COMPRADO)).toHaveCount(0);
    await expect(page.locator("[data-resultados]")).toHaveText("1 plato encontrado");
    await page.getByLabel("Buscar plato por nombre").fill("TALLARÍN");
    await expect(tarjeta(page, TALLARIN)).toBeVisible();
    expect(llamadas, "filtrar no debe volver a llamar al servidor").toEqual([]);
  });

  test("CA2: los filtros se combinan, el resultado cumple todos a la vez; limpiar restablece; estado vacío en español", async ({ page }) => {
    await abrirCartaDeLaSedeDePrueba(page);
    await expect(page.locator("[data-resultados]")).toHaveText("4 platos encontrados");

    // Etiqueta Picante + precio máximo 12 -> solo el tallarín (12 S/ y picante).
    await page.getByLabel("Etiqueta", { exact: true }).selectOption("PICANTE");
    await page.getByLabel("Precio máximo (S/)").fill("12");
    await expect(tarjeta(page, TALLARIN)).toBeVisible();
    await expect(page.locator("[data-disponible]")).toHaveCount(1);

    // Etiqueta Picante + precio máximo 11 -> nada cumple todo a la vez: estado vacío.
    await page.getByLabel("Precio máximo (S/)").fill("11");
    await expect(page.locator("[data-sin-resultados]")).toContainText("No encontramos platos con esos filtros.");
    await expect(page.locator("[data-resultados]")).toHaveText("0 platos encontrados");

    // Limpiar desde el estado vacío restablece toda la carta.
    await page.locator("[data-limpiar-vacio]").click();
    await expect(page.locator("[data-resultados]")).toHaveText("4 platos encontrados");
    await expect(page.getByLabel("Etiqueta", { exact: true })).toHaveValue("");
    await expect(page.getByLabel("Precio máximo (S/)")).toHaveValue("");

    // Categoría + precio mínimo.
    await page.getByLabel("Precio mínimo (S/)").fill("20");
    await expect(tarjeta(page, AJI)).toBeVisible();
    await expect(page.locator("[data-disponible]")).toHaveCount(1);
    await page.locator("[data-limpiar-filtros]").click();
    await expect(page.locator("[data-disponible]")).toHaveCount(4);
    await expect(tarjeta(page, PRODUCTO_NO_COMPRADO)).toBeVisible();
  });

  test("es usable a 360 px: sin desborde horizontal y con los controles al alcance", async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 740 });
    await abrirCartaDeLaSedeDePrueba(page);
    await page.getByLabel("Buscar plato por nombre").fill("aji");
    await expect(tarjeta(page, AJI)).toBeVisible();
    const ancho = await page.evaluate(() => ({ doc: document.documentElement.scrollWidth, vista: window.innerWidth }));
    expect(ancho.doc).toBeLessThanOrEqual(ancho.vista);
    await expect(page.getByRole("button", { name: "Limpiar filtros" })).toBeVisible();
  });
});

test.describe("Carta con efecto visual (HU-17 CA2)", () => {
  test.beforeEach(async ({ request }) => {
    await prepararEscenario(request);
  });
  test.afterEach(async ({ request }) => {
    await desactivarSedePorNombre(request, NOMBRE_SEDE);
  });

  test("a 360 px y con «reducir movimiento» la carta carga sin errores de consola y sigue siendo usable", async ({ browser }) => {
    const contexto = await browser.newContext({ viewport: { width: 360, height: 740 }, reducedMotion: "reduce" });
    const page = await contexto.newPage();
    const errores = [];
    page.on("console", (m) => m.type() === "error" && errores.push(m.text()));
    page.on("pageerror", (e) => errores.push(e.message));
    try {
      await abrirCartaDeLaSedeDePrueba(page);
      const portada = page.getByRole("region", { name: /^Cabecera de la sede/ });
      await expect(portada.getByRole("heading", { level: 1, name: "Raíz Andina", exact: true })).toBeVisible();
      await expect(portada.locator("[data-placa-sede]").getByText(NOMBRE_SEDE, { exact: true })).toBeVisible();
      await expect(page.locator("[data-disponible]", { hasText: PRODUCTO_COMPRADO })).toBeVisible();
      await page.mouse.wheel(0, 900);
      await page.waitForTimeout(250);
      await page.mouse.wheel(0, -900);
      const ancho = await page.evaluate(() => ({ doc: document.documentElement.scrollWidth, vista: window.innerWidth }));
      expect(ancho.doc).toBeLessThanOrEqual(ancho.vista);
      expect(errores, `Errores: ${errores.join("; ")}`).toEqual([]);
    } finally {
      await contexto.close();
    }
  });
});
