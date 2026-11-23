import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { login } from "./helpers";

test.describe("Mensajes en español y estados vacíos", () => {
  test("un fallo de red se explica en español, sin el mensaje técnico", async ({ page }) => {
    await page.route("**/api/sedes", (route) => route.abort("failed"));
    await page.goto("/elegir-sede");

    await expect(page.getByRole("alert")).toHaveText(
      "No pudimos conectarnos al servidor. Revisa tu conexión e inténtalo nuevamente."
    );
  });

  test("takeaway muestra un estado vacío cuando la carta no tiene platillos", async ({ page }) => {
    await page.route("**/api/categorias*", (route) =>
      route.fulfill({ contentType: "application/json", body: "[]" })
    );
    await page.goto("/takeaway");

    await expect(page.getByRole("heading", { name: "No hay platillos disponibles" })).toBeVisible();
  });

  test("el panel de sedes explica cuando aún no existe ninguna", async ({ page }) => {
    await page.route("**/api/sedes/admin", (route) =>
      route.fulfill({ contentType: "application/json", body: "[]" })
    );
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");

    await expect(page.getByRole("heading", { name: "Todavía no hay sedes" })).toBeVisible();
  });
});
