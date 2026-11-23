import { test, expect } from "@playwright/test";
import { emailUnico, login } from "./helpers";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";

// P25: escribir seguido en un campo de un modal no debe perder el foco ni cortar el texto
// (antes cada tecla reiniciaba el efecto del modal, que reenfocaba el botón X de cerrar).
async function escribirSeguido(campo, texto) {
  await campo.click();
  await campo.fill(""); // el campo puede venir con valor (editar, capacidad 4): se escribe desde cero, tecla a tecla
  await expect(campo).toBeFocused();
  await campo.pressSequentially(texto, { delay: 30 });
  await expect(campo).toHaveValue(texto);
  await expect(campo).toBeFocused();
}

test.describe("Los modales conservan el foco al escribir", () => {
  test("Nuevo insumo, Reponer y Editar aceptan texto continuo", async ({ page }) => {
    const nombre = `Insumo foco ${emailUnico("foco").split("@")[0]}`.slice(0, 40);
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/inventario");
    await page.getByRole("button", { name: "Nuevo insumo" }).click();
    const dialogo = page.getByRole("dialog");
    await escribirSeguido(dialogo.getByLabel("Nombre"), nombre);
    await escribirSeguido(dialogo.getByLabel("Stock inicial"), "12.5");
    await escribirSeguido(dialogo.getByLabel("Stock mínimo"), "3");
    await dialogo.getByRole("button", { name: "Registrar insumo" }).click();

    const tarjeta = page.locator(`[data-insumo="${nombre}"]`);
    await tarjeta.getByRole("button", { name: "Reponer" }).click();
    await escribirSeguido(page.getByRole("dialog").getByLabel("Cantidad a reponer"), "7.25");
    await escribirSeguido(page.getByRole("dialog").getByLabel("Motivo"), "Compra del mercado");
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);

    await tarjeta.getByRole("button", { name: "Editar" }).click();
    await escribirSeguido(page.getByRole("dialog").getByLabel("Nombre"), `${nombre} B`);
  });

  test("Agregar mesa acepta número y capacidad escritos seguidos", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/mesas");
    await page.getByRole("button", { name: "Agregar mesa" }).click();
    const dialogo = page.getByRole("dialog", { name: "Agregar mesa" });
    await escribirSeguido(dialogo.getByLabel("Número de la mesa"), "987");
    await escribirSeguido(dialogo.getByLabel("Capacidad (personas)"), "12");
  });

  test("el foco inicial va al primer control una sola vez y Escape cierra", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/inventario");
    await page.getByRole("button", { name: "Nuevo insumo" }).click();
    await expect(page.getByRole("dialog").getByRole("button", { name: "Cerrar diálogo" })).toBeFocused();
    await page.getByRole("dialog").getByLabel("Nombre").click();
    await page.waitForTimeout(400); // el foco inicial no vuelve a ejecutarse
    await expect(page.getByRole("dialog").getByLabel("Nombre")).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
  });
});
