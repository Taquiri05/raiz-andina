import { test, expect } from "@playwright/test";
import {
  agregarProductoDisponible,
  completarCheckoutInvitado,
  elegirPrimeraSede,
  emailUnico,
} from "./helpers";

async function recargarSinEstadoDeNavegacion(page) {
  await page.evaluate(() => window.history.replaceState({}, "", window.location.href));
  await page.reload();
}

test.describe("Recarga del pedido", () => {
  test("un invitado conserva confirmación y pago al recargar", async ({ page }) => {
    await elegirPrimeraSede(page);
    await agregarProductoDisponible(page);
    await page.goto("/carrito");
    await completarCheckoutInvitado(page, {
      nombre: "Invitado recarga",
      telefono: "987654321",
      email: emailUnico("recarga"),
    });

    await expect(page).toHaveURL(/\/pedido\/confirmacion\?codigo=RAIZ-/);
    const codigo = (await page.getByText(/RAIZ-[A-Z0-9]{6}/).textContent()).trim();

    await recargarSinEstadoDeNavegacion(page);
    await expect(page.getByRole("heading", { name: "¡Pedido recibido!" })).toBeVisible();
    await expect(page.getByText(codigo)).toBeVisible();

    await page.getByRole("button", { name: "Pagar ahora" }).click();
    await expect(page).toHaveURL(new RegExp(`/checkout/pago\\?codigo=${codigo}`));
    await expect(page.getByRole("heading", { name: "Pago de tu pedido", exact: true })).toBeVisible();

    await recargarSinEstadoDeNavegacion(page);
    await expect(page.getByRole("heading", { name: "Pago de tu pedido", exact: true })).toBeVisible();
    await expect(page.getByText(codigo)).toBeVisible();
  });
});
