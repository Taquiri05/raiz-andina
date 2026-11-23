// =============================================================================
// e2e/paso09-menu-cliente.spec.js
// Menú Digital cliente (RF-MEN-00 a 02): carta pública por sede, con
// disponibilidad real y el parallax GSAP del hero. Corre contra el backend
// y el frontend reales, usando los productos sembrados por backend/seed.py
// (incluido "Mondongo Ayacuchano", agotado a propósito en las 3 sedes).
// =============================================================================
import { test, expect } from "@playwright/test";
import { elegirPrimeraSede } from "./helpers";

test.describe("Paso 9 — Menú Digital cliente", () => {
  test("sin sede elegida, entrar a la carta redirige a /elegir-sede", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL("/elegir-sede");
  });

  test("con sede elegida, la carta muestra categorías y productos de esa sede", async ({ page }) => {
    await elegirPrimeraSede(page);

    await expect(page).toHaveURL("/");
    await expect(page.getByRole("heading", { name: "Platos Criollos" })).toBeVisible();
    await expect(page.getByText("Puca Picante")).toBeVisible();
  });

  test("un producto agotado se muestra atenuado con la etiqueta Agotado, no oculto", async ({ page }) => {
    await elegirPrimeraSede(page);
    await expect(page).toHaveURL("/");

    const tarjeta = page.locator('[data-disponible="false"]', {
      hasText: "Mondongo Ayacuchano",
    });
    await expect(tarjeta).toBeVisible();
    await expect(tarjeta.getByText("Agotado")).toBeVisible();
  });

  test("la carta y el parallax cargan sin errores de consola", async ({ page }) => {
    const erroresConsola = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") erroresConsola.push(msg.text());
    });
    const erroresPagina = [];
    page.on("pageerror", (err) => erroresPagina.push(err.message));

    await elegirPrimeraSede(page);
    await expect(page).toHaveURL("/");
    await expect(page.getByRole("heading", { name: "Platos Criollos" })).toBeVisible();

    // Dispara el ScrollTrigger del hero (parallax) y vuelve arriba.
    await page.mouse.wheel(0, 800);
    await page.waitForTimeout(300);
    await page.mouse.wheel(0, -400);
    await page.waitForTimeout(150);

    expect(erroresConsola, `Errores de consola: ${erroresConsola.join("; ")}`).toEqual([]);
    expect(erroresPagina, `Errores de página: ${erroresPagina.join("; ")}`).toEqual([]);
  });
});
