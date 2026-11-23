import { test, expect } from "@playwright/test";
import { emailUnico, login } from "./helpers";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";

test("un administrador registra y repone un insumo de su sede", async ({ page }) => {
  const nombre = `Insumo E2E ${emailUnico("stock").split("@")[0]}`.slice(0, 70);
  await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
  await expect(page).toHaveURL("/admin/sede/pedidos");

  await page.goto("/admin/sede/inventario");
  await expect(page.getByRole("heading", { name: "Inventario de la sede" })).toBeVisible();
  await page.getByRole("button", { name: "Nuevo insumo" }).click();
  await page.getByRole("dialog").getByLabel("Nombre").fill(nombre);
  await page.getByRole("dialog").getByLabel("Stock inicial").fill("2");
  await page.getByRole("dialog").getByLabel("Stock mínimo").fill("1");
  await page.getByRole("dialog").getByRole("button", { name: "Registrar insumo" }).click();

  const tarjeta = page.locator(`[data-insumo="${nombre}"]`);
  await expect(tarjeta).toContainText("2 kg disponibles");
  await tarjeta.getByRole("button", { name: "Reponer" }).click();
  await page.getByLabel("Cantidad a reponer").fill("3");
  await page.getByRole("button", { name: "Guardar movimiento" }).click();
  await expect(tarjeta).toContainText("5 kg disponibles");
  await expect(page.getByText("Stock actualizado y movimiento registrado.")).toBeVisible();

  // Limpieza: el insumo de la prueba se desactiva para no acumular insumos activos en raiz_andina_e2e.
  await tarjeta.getByRole("button", { name: `Desactivar ${nombre}` }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Sí, desactivar" }).click();
  await expect(page.locator(`[data-insumo="${nombre}"]`)).toHaveCount(0);
});
