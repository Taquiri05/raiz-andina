// =============================================================================
// e2e/paso08-cimientos.spec.js
// Blindaje retroactivo del Paso 8 (Cimientos): roles, autenticación, sede y
// rutas protegidas. Corre contra el backend y el frontend reales (nada
// mockeado) usando las cuentas semilla de backend/seed.py.
//
// Cada test es independiente: Playwright le da a cada uno un contexto de
// navegador nuevo (sin localStorage compartido), así que ninguno depende de
// que otro haya corrido antes ni del orden de ejecución.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { emailUnico, login, registrar } from "./helpers";

test.describe("Paso 8 — Cimientos", () => {
  test("1. registro de cliente nuevo termina con sesión iniciada", async ({ page }) => {
    const datos = {
      nombre: "Cliente E2E",
      email: emailUnico("registro"),
      password: "ClienteE2E123!",
      telefono: "987654321",
    };

    await registrar(page, datos);

    // RegistroPage navega a "/", pero en un contexto de test limpio (sin
    // sede elegida) "/" redirige a /elegir-sede (RF-MEN-00, Paso 9) — ese
    // segundo salto es esperado, así que no fijamos una URL exacta acá.
    // Lo que importa es que la sesión quedó iniciada (el navbar está
    // presente en ambas páginas).
    await expect(page.getByRole("button", { name: "Salir" })).toBeVisible();
    await expect(page.getByText(datos.nombre)).toBeVisible();
  });

  test("1b. cliente consulta su perfil y ve un historial vacío en español", async ({ page }) => {
    const datos = {
      nombre: "Cuenta E2E",
      email: emailUnico("cuenta"),
      password: "ClienteE2E123!",
      telefono: "987654321",
    };

    await registrar(page, datos);
    await page.getByRole("link", { name: datos.nombre, exact: true }).click();

    await expect(page).toHaveURL("/mi-cuenta");
    await expect(page.getByRole("heading", { name: "Mi cuenta" })).toBeVisible();
    await expect(page.getByText(datos.email)).toBeVisible();
    await expect(page.getByText("Aún no tienes pedidos")).toBeVisible();
  });

  test("2. elegir una sede se refleja en el navbar", async ({ page }) => {
    await page.goto("/elegir-sede");

    const primeraSede = page.getByRole("heading", { level: 3 }).first();
    await expect(primeraSede).toBeVisible();
    const nombreSede = (await primeraSede.textContent()).trim();

    await primeraSede.click();

    await expect(page).toHaveURL("/");
    await expect(page.getByRole("link", { name: nombreSede }).first()).toBeVisible();
  });

  test("3a. SUPER_ADMIN inicia sesión y cae en /super-admin", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);

    // /super-admin redirige a su sección por defecto (Paso 14, ver AdminSedeLayout/SuperAdminLayout).
    await expect(page).toHaveURL("/super-admin/sedes");
    await expect(page.locator("header")).toContainText("SUPER_ADMIN");
  });

  test("3b. ADMIN_SEDE inicia sesión, cae en /admin/sede/pedidos y ve su sede", async ({ page }) => {
    const cuenta = CUENTAS_SEMILLA.ADMIN_SEDE_1;
    await login(page, cuenta);

    await expect(page).toHaveURL("/admin/sede/pedidos");
    await expect(page.locator("header")).toContainText("ADMIN_SEDE");
    await expect(page.locator("header")).toContainText(`sede ${cuenta.sedeId}`);
  });

  test("3c. COCINA inicia sesión, cae en /cocina y ve su sede", async ({ page }) => {
    const cuenta = CUENTAS_SEMILLA.COCINA_1;
    await login(page, cuenta);

    await expect(page).toHaveURL("/cocina");
    await expect(page.locator("header")).toContainText("COCINA");
    await expect(page.locator("header")).toContainText(`sede ${cuenta.sedeId}`);
  });

  test("4. un CLIENTE no puede entrar a /super-admin por URL directa", async ({ page }) => {
    // Cliente propio de este test (no el del punto 1) para que el test siga
    // siendo independiente aunque el de registro no haya corrido.
    await registrar(page, {
      nombre: "Cliente Bloqueo",
      email: emailUnico("bloqueo"),
      password: "ClienteE2E123!",
    });

    await page.goto("/super-admin");

    // ProtectedRoute manda a "/"; como este cliente de prueba no tiene sede
    // elegida, "/" a su vez redirige a /elegir-sede (Paso 9) — un segundo
    // salto esperado. Lo que de verdad importa es que nunca llega a
    // /super-admin ni se llega a ver su contenido.
    await expect(page).not.toHaveURL(/\/super-admin/);
    await expect(page.getByText("Panel de Súper Administrador")).not.toBeVisible();
  });

  test("5. la sesión persiste después de recargar la página", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await expect(page).toHaveURL("/super-admin/sedes");

    await page.reload();

    // Si la sesión no persistiera, ProtectedRoute mandaría a /login.
    await expect(page).toHaveURL("/super-admin/sedes");
    await expect(page.locator("header")).toContainText("SUPER_ADMIN");
  });
});
