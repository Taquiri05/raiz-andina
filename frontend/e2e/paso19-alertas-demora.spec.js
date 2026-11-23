// =============================================================================
// e2e/paso19-alertas-demora.spec.js
// Alerta de pedido demorado (RF-PED-11, RF-NOT-05, HU-25, HU-35 CA1).
// Corre contra el backend y el frontend reales; usa las rutas /api/dev para
// envejecer un pedido y ejecutar la tarea periódica sin esperar 15 minutos.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { crearPedidoPagadoEnvejecido, ejecutarAlertaDemora, login } from "./helpers";

async function entrarAAlertas(page, cuenta) {
  await login(page, cuenta);
  await page.waitForURL("/admin/sede/pedidos");
  await page.goto("/admin/sede/alertas");
  await expect(page.getByRole("heading", { name: "Alertas de pedidos demorados" })).toBeVisible();
}

test.describe("Alerta de pedido demorado", () => {
  test("el administrador de sede recibe el aviso en vivo y queda en la lista del día", async ({ page, request }) => {
    await entrarAAlertas(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    const pedido = await crearPedidoPagadoEnvejecido(request, 1);

    await ejecutarAlertaDemora(request);

    const aviso = page.locator("[data-alerta-nueva]");
    await expect(aviso).toBeVisible();
    await expect(aviso).toContainText(pedido.codigo);
    await expect(aviso).toHaveAttribute("role", "alert");
    await expect(page.locator(`[data-alerta-demora="${pedido.codigo}"]`)).toContainText("Demorado");
    await expect(page.locator("[data-contador-alertas]")).toBeVisible();

    await aviso.getByRole("button", { name: "Cerrar" }).click();
    await expect(aviso).toHaveCount(0);

    // Una segunda ejecución no repite la alerta (una por pedido y estado).
    await ejecutarAlertaDemora(request);
    await expect(page.locator(`[data-alerta-demora="${pedido.codigo}"]`)).toHaveCount(1);
    await expect(aviso).toHaveCount(0);

    // Sobrevive a una recarga porque sale del endpoint, no solo del socket.
    await page.reload();
    await expect(page.locator(`[data-alerta-demora="${pedido.codigo}"]`)).toBeVisible();
  });

  test("otra sede no ve ni recibe la alerta", async ({ page, request }) => {
    await entrarAAlertas(page, CUENTAS_SEMILLA.ADMIN_SEDE_2);
    const pedido = await crearPedidoPagadoEnvejecido(request, 1);

    await ejecutarAlertaDemora(request);
    await page.reload();

    await expect(page.getByRole("heading", { name: "Alertas de pedidos demorados" })).toBeVisible();
    await expect(page.locator(`[data-alerta-demora="${pedido.codigo}"]`)).toHaveCount(0);
    await expect(page.locator("[data-alerta-nueva]")).toHaveCount(0);
  });

  test("desde otra pestaña del panel igual aparece el aviso y enlaza a la lista", async ({ page, request }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/pedidos");
    const pedido = await crearPedidoPagadoEnvejecido(request, 1);

    await ejecutarAlertaDemora(request);

    const aviso = page.locator("[data-alerta-nueva]");
    await expect(aviso).toContainText(pedido.codigo);
    await aviso.getByRole("link", { name: "Ver alertas" }).click();
    await expect(page).toHaveURL(/\/admin\/sede\/alertas$/);
    await expect(page.locator(`[data-alerta-demora="${pedido.codigo}"]`)).toBeVisible();
  });

  test("si falla la carga se muestra el error en español y se puede reintentar", async ({ page }) => {
    let fallar = true;
    await page.route("**/api/admin/alertas-demora**", (ruta) =>
      fallar
        ? ruta.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ error: "Error interno del servidor." }) })
        : ruta.continue()
    );
    await entrarAAlertas(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await expect(page.getByRole("alert").filter({ hasText: "Error interno" })).toBeVisible();

    fallar = false;
    await page.getByRole("button", { name: "Reintentar" }).click();
    await expect(page.getByRole("alert").filter({ hasText: "Error interno" })).toHaveCount(0);
  });

  test("sin alertas muestra el estado vacío en español", async ({ page }) => {
    await page.route("**/api/admin/alertas-demora**", (ruta) =>
      ruta.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [], total: 0, page: 1, page_size: 20, pages: 1 }) })
    );
    await entrarAAlertas(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await expect(page.getByText("Sin pedidos demorados hoy")).toBeVisible();
  });
});
