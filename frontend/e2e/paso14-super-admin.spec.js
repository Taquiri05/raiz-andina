// =============================================================================
// e2e/paso14-super-admin.spec.js
// Panel de Súper Administrador (RF-ADM-01, RF-AUT-08). Corre contra el
// backend y el frontend reales, usando superadmin@raizandina.pe de
// backend/seed.py.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { conSedeDesactivadaAlFinal, login, loginPorApi } from "./helpers";

test.describe("Paso 14 — Panel de Súper Administrador", () => {
  test("1. SUPER_ADMIN inicia sesión y el panel muestra las 3 sedes y las cuentas existentes", async ({
    page,
  }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");

    await expect(page.getByRole("heading", { name: "Sedes" })).toBeVisible();
    await expect(page.locator('[data-sede="Sede 1"]')).toBeVisible();
    await expect(page.locator('[data-sede="Sede 2"]')).toBeVisible();
    await expect(page.locator('[data-sede="Sede 3"]')).toBeVisible();

    await page.getByRole("link", { name: "Cuentas" }).click();
    await expect(page.getByRole("heading", { name: "Cuentas de personal" })).toBeVisible();
    await expect(page.locator('[data-cuenta="admin.sede1@raizandina.pe"]')).toBeVisible();
    await expect(page.locator('[data-cuenta="cocina.sede1@raizandina.pe"]')).toBeVisible();
    // Rediseño de Cuentas: resumen, pestañas (Activas por defecto) y roles con nombre legible.
    await expect(page.locator("[data-resumen-cuentas]")).toBeVisible();
    await expect(page.getByRole("tab", { name: /Activas/ })).toHaveAttribute("aria-selected", "true");
    await expect(page.locator('[data-cuenta="admin.sede1@raizandina.pe"]')).toContainText("Administrador de sede");
    await expect(page.locator('[data-cuenta="cocina.sede1@raizandina.pe"]')).not.toContainText("COCINA");
  });

  test("2. crear una sede nueva la agrega a la lista y aparece en /elegir-sede del cliente", async ({
    page,
    request,
  }) => {
    const nombre = `Sede E2E ${Date.now()}`;
    // La sede se crea por la interfaz y, pase lo que pase, se desactiva al terminar.
    await conSedeDesactivadaAlFinal(request, nombre, async () => {
      await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
      await page.waitForURL("/super-admin/sedes");

      await page.getByRole("button", { name: "Nueva sede" }).click();
      await page.locator('input[name="nombre"]').fill(nombre);
      await page.locator('input[name="direccion"]').fill("Jr. E2E 100, Ayacucho");
      await page.getByRole("button", { name: "Crear sede" }).click();

      const tarjeta = page.locator(`[data-sede="${nombre}"]`);
      await expect(tarjeta).toBeVisible();
      await expect(tarjeta).toHaveAttribute("data-activa", "true");

      await page.goto("/elegir-sede");
      await expect(page.getByRole("heading", { name: nombre })).toBeVisible();
    });
  });

  test("3. desactivar una sede la saca de /elegir-sede del cliente", async ({ page, request }) => {
    const nombre = `Sede E2E Desactivar ${Date.now()}`;
    // Si la prueba falla antes de desactivarla por la interfaz, la limpieza la desactiva igual.
    await conSedeDesactivadaAlFinal(request, nombre, async () => {
      await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
      await page.waitForURL("/super-admin/sedes");

      await page.getByRole("button", { name: "Nueva sede" }).click();
      await page.locator('input[name="nombre"]').fill(nombre);
      await page.locator('input[name="direccion"]').fill("Jr. E2E 200, Ayacucho");
      await page.getByRole("button", { name: "Crear sede" }).click();

      const tarjeta = page.locator(`[data-sede="${nombre}"]`);
      await expect(tarjeta).toBeVisible();
      await tarjeta.getByRole("button", { name: `Desactivar sede ${nombre}` }).click();
      // Las sedes inactivas se ocultan por defecto: desaparece de la lista y aparece como inactiva con «Ver inactivas».
      await expect(tarjeta).toHaveCount(0);
      await page.getByRole("button", { name: /Ver inactivas/ }).click();
      await expect(tarjeta).toHaveAttribute("data-activa", "false");

      await page.goto("/elegir-sede");
      await expect(page.getByRole("heading", { name: nombre })).toHaveCount(0);
    });
  });

  test("4. crear una cuenta ADMIN_SEDE nueva asignada a una sede queda creada correctamente", async ({
    page,
    request,
  }) => {
    const email = `admin.e2e.${Date.now()}@raizandina.pe`;

    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Cuentas" }).click();

    await page.getByRole("button", { name: "Nueva cuenta" }).click();
    await page.locator('input[name="nombre"]').fill("Admin E2E");
    await page.locator('input[name="email"]').fill(email);
    await page.locator('input[name="password"]').fill("ClaveSegura123");
    await page.locator('select[name="rol"]').selectOption("ADMIN_SEDE");
    await page.locator('select[name="sede_id"]').selectOption({ label: "Sede 2" });
    await page.getByRole("button", { name: "Crear cuenta" }).click();

    await expect(page.locator(`[data-cuenta="${email}"]`)).toBeVisible();

    // Confirma que quedó creada de verdad y puede loguearse (fuera de la UI).
    const token = await loginPorApi(request, { email, password: "ClaveSegura123" });
    expect(token).toBeTruthy();
  });

  test("5. una segunda cuenta COCINA activa para una sede que ya tiene una muestra un error claro", async ({
    page,
  }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Cuentas" }).click();

    await page.getByRole("button", { name: "Nueva cuenta" }).click();
    await page.locator('input[name="nombre"]').fill("Cocina Duplicada E2E");
    await page.locator('input[name="email"]').fill(`cocina.dup.${Date.now()}@raizandina.pe`);
    await page.locator('input[name="password"]').fill("ClaveSegura123");
    await page.locator('select[name="rol"]').selectOption("COCINA");
    // Sede 1 ya tiene una cuenta de Cocina activa sembrada (cocina.sede1@raizandina.pe).
    await page.locator('select[name="sede_id"]').selectOption({ label: "Sede 1" });
    await page.getByRole("button", { name: "Crear cuenta" }).click();

    await expect(
      page.getByText("Ya existe una cuenta de Cocina activa en esta sede.")
    ).toBeVisible();
    // El modal sigue abierto y usable, no se rompió la UI.
    await expect(page.getByRole("button", { name: "Crear cuenta" })).toBeVisible();
  });

  test("5b. editar, cambiar de sede y desactivar una cuenta desde el menú «⋯»", async ({ page }) => {
    const email = `mozo.gestion.${Date.now()}@raizandina.pe`;
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Cuentas" }).click();

    await page.getByRole("button", { name: "Nueva cuenta" }).click();
    await page.locator('input[name="nombre"]').fill("Mozo Gestion");
    await page.locator('input[name="email"]').fill(email);
    await page.locator('input[name="password"]').fill("ClaveSegura123");
    await page.locator('select[name="rol"]').selectOption("MOZO");
    await page.locator('select[name="sede_id"]').selectOption({ label: "Sede 1" });
    await page.getByRole("button", { name: "Crear cuenta" }).click();
    const fila = page.locator(`[data-cuenta="${email}"]`);
    await expect(fila).toContainText("Mozo");
    await expect(fila).toContainText("Nunca");

    // Editar nombre.
    await fila.getByRole("button", { name: /^Acciones de/ }).click();
    await page.getByRole("menuitem", { name: "Editar" }).click();
    const editar = page.getByRole("dialog", { name: "Editar cuenta" });
    await editar.locator('input[name="nombre"]').fill("Mozo Gestion Editado");
    await editar.getByRole("button", { name: "Guardar cambios" }).click();
    await expect(page.getByText("Se guardaron los cambios de Mozo Gestion Editado.")).toBeVisible();

    // Cambiar de sede: el diálogo avisa que se cierra su sesión y solo ofrece sedes activas.
    await fila.getByRole("button", { name: /^Acciones de/ }).click();
    await page.getByRole("menuitem", { name: "Cambiar de sede" }).click();
    const sede = page.getByRole("dialog", { name: "Cambiar de sede" });
    await expect(sede.getByText("cerrará la sesión")).toBeVisible();
    await sede.locator('select[name="nueva_sede"]').selectOption({ label: "Sede 2" });
    await sede.getByRole("button", { name: "Cambiar de sede y cerrar su sesión" }).click();
    await expect(fila).toContainText("Sede 2");

    // Desactivar: explica que no podrá iniciar sesión y la cuenta pasa a la pestaña Inactivas.
    await fila.getByRole("button", { name: /^Acciones de/ }).click();
    await page.getByRole("menuitem", { name: "Desactivar" }).click();
    const baja = page.getByRole("dialog", { name: "Desactivar cuenta" });
    await expect(baja.getByText("no podrá iniciar sesión")).toBeVisible();
    await baja.getByRole("button", { name: "Desactivar cuenta" }).click();
    await expect(fila).toHaveCount(0);
    await page.getByRole("tab", { name: /Inactivas/ }).click();
    await expect(fila).toBeVisible();
  });

  test("5c. desactivar pide confirmación y se puede cancelar sin cambiar nada", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Cuentas" }).click();
    const fila = page.locator('[data-cuenta="cocina.sede1@raizandina.pe"]');
    await fila.getByRole("button", { name: /^Acciones de/ }).click();
    await page.getByRole("menuitem", { name: "Desactivar" }).click();
    const dialogo = page.getByRole("dialog", { name: "Desactivar cuenta" });
    await expect(dialogo.getByText("no podrá iniciar sesión")).toBeVisible();
    await dialogo.getByRole("button", { name: "Cancelar" }).click();
    await expect(dialogo).toHaveCount(0);
    await expect(fila).toContainText("Activa");
  });

  test("6a. un ADMIN_SEDE que intente entrar a /super-admin por URL sigue bloqueado", async ({
    page,
  }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/super-admin/sedes");
    // ProtectedRoute manda a "/"; de ahí, sin sede de cliente elegida en este
    // navegador, CartaDigitalPage redirige a /elegir-sede — lo que importa
    // acá es que en ningún momento se quede dentro de /super-admin.
    await expect(page).not.toHaveURL(/\/super-admin/);
  });

  test("6b. un COCINA que intente entrar a /super-admin por URL sigue bloqueado", async ({
    page,
  }) => {
    await login(page, CUENTAS_SEMILLA.COCINA_1);
    await page.waitForURL("/cocina");
    await page.goto("/super-admin/usuarios");
    await expect(page).not.toHaveURL(/\/super-admin/);
  });
});
