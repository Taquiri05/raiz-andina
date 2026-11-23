// =============================================================================
// e2e/paginacion-admin-sede.spec.js
// Pedidos y Alertas del administrador de sede paginados (page / page_size).
// Las respuestas se simulan para no depender del volumen sembrado; el contrato
// real del backend lo cubren las pruebas de integración de pytest.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { login } from "./helpers";

const TOTAL = 45;
const TAMANO = 20;

const pedido = (n) => ({
  id: n, codigo: `RA-PAG${String(n).padStart(4, "0")}`, estado: "RECIBIDO", estado_pago: "CONFIRMADO",
  modalidad: "RECOJO", invitado_nombre: `Cliente ${n}`, total: "25.00", created_at: "2026-11-15T15:00:00",
});
const alerta = (n) => ({
  id: n, pedido_id: n, codigo: `RA-ALE${String(n).padStart(4, "0")}`, sede_id: 1,
  estado: "RECIBIDO", umbral_min: 15, alertado_at: "2026-11-15T15:00:00",
});

function pagina(items, pageNum, size, total) {
  const desde = (pageNum - 1) * size;
  return { items: items.slice(desde, desde + size), total, page: pageNum, page_size: size, pages: Math.ceil(total / size) };
}

async function simular(page, patron, generar, consultas) {
  const todos = Array.from({ length: TOTAL }, (_, i) => generar(TOTAL - i));
  await page.route(patron, (ruta) => {
    const url = new URL(ruta.request().url());
    consultas.push(Object.fromEntries(url.searchParams));
    const numero = Number(url.searchParams.get("page") || 1);
    const tamano = Number(url.searchParams.get("page_size") || TAMANO);
    return ruta.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(pagina(todos, numero, tamano, TOTAL)) });
  });
}

test.describe("Paginación del administrador de sede", () => {
  test("Pedidos: Anterior/Siguiente, total visible y filtros que vuelven a la página 1", async ({ page }) => {
    const consultas = [];
    await simular(page, "**/api/admin/pedidos?*", pedido, consultas);
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/pedidos");

    const estado = page.locator("[data-paginador] [role=status]");
    await expect(estado).toHaveText(`${TOTAL} pedidos · Página 1 de 3`);
    await expect(page.locator("[data-codigo]")).toHaveCount(TAMANO);
    await expect(page.getByRole("button", { name: "Anterior" })).toBeDisabled();
    expect(consultas[0]).toMatchObject({ page: "1", page_size: String(TAMANO) });

    await page.getByRole("button", { name: "Siguiente" }).click();
    await expect(estado).toHaveText(`${TOTAL} pedidos · Página 2 de 3`);
    await page.getByRole("button", { name: "Siguiente" }).click();
    await expect(estado).toHaveText(`${TOTAL} pedidos · Página 3 de 3`);
    await expect(page.locator("[data-codigo]")).toHaveCount(TOTAL - 2 * TAMANO);
    await expect(page.getByRole("button", { name: "Siguiente" })).toBeDisabled();

    await page.getByLabel("Filtrar por estado del pedido").selectOption("RECIBIDO");
    await expect(estado).toHaveText(`${TOTAL} pedidos · Página 1 de 3`);
    expect(consultas.at(-1)).toMatchObject({ page: "1", estado: "RECIBIDO" });
    await page.getByRole("button", { name: "Siguiente" }).click();
    await expect(estado).toHaveText(`${TOTAL} pedidos · Página 2 de 3`);
    expect(consultas.at(-1)).toMatchObject({ page: "2", estado: "RECIBIDO" });
  });

  test("Pedidos: el estado vacío no muestra paginador", async ({ page }) => {
    await page.route("**/api/admin/pedidos?*", (ruta) =>
      ruta.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(pagina([], 1, TAMANO, 0)) })
    );
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/pedidos");
    await expect(page.getByRole("heading", { name: "No hay pedidos con estos filtros" })).toBeVisible();
    await expect(page.locator("[data-paginador]")).toHaveCount(0);
  });

  test("Alertas: paginador y la insignia muestra el total real, no el de la página", async ({ page }) => {
    const consultas = [];
    await simular(page, "**/api/admin/alertas-demora*", alerta, consultas);
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/alertas");

    const estado = page.locator("[data-paginador] [role=status]");
    await expect(estado).toHaveText(`${TOTAL} alertas · Página 1 de 3`);
    await expect(page.locator("[data-alerta-demora]")).toHaveCount(TAMANO);
    await expect(page.locator("[data-contador-alertas]")).toContainText(String(TOTAL));
    expect(consultas.at(-1)).toMatchObject({ page: "1", page_size: String(TAMANO) });

    await page.getByRole("button", { name: "Siguiente" }).click();
    await expect(estado).toHaveText(`${TOTAL} alertas · Página 2 de 3`);
    await expect(page.locator("[data-alerta-demora]").first()).toContainText(`RA-ALE${String(TOTAL - TAMANO).padStart(4, "0")}`);
    await expect(page.locator("[data-contador-alertas]")).toContainText(String(TOTAL));
  });
});
