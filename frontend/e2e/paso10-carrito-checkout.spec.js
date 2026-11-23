// =============================================================================
// e2e/paso10-carrito-checkout.spec.js
// Carrito + Checkout (RF-PED-01 a 03, HU-18/19). Corre contra el backend y
// el frontend reales, usando los productos sembrados por backend/seed.py.
// El pago con Culqi es el Paso 12: acá el flujo termina con el pedido creado
// en estado_pago PENDIENTE y su código público (RAIZ-XXXXXX) visible.
// =============================================================================
import { test, expect } from "@playwright/test";
import {
  elegirPrimeraSede,
  agregarProductoDisponible,
  completarCheckoutInvitado,
  emailUnico,
} from "./helpers";

test.describe("Carrito y datos del pedido", () => {
  test("agregar un producto disponible actualiza el contador del navbar", async ({ page }) => {
    await elegirPrimeraSede(page);
    await expect(page).toHaveURL("/");

    await agregarProductoDisponible(page);

    await expect(page.locator('a[href="/carrito"]')).toContainText("1");
  });

  test("invitado completa su pedido en modalidad RECOJO y llega a la confirmación", async ({
    page,
  }) => {
    await elegirPrimeraSede(page);
    await agregarProductoDisponible(page);

    await page.goto("/carrito");
    await expect(page.getByRole("heading", { name: "Tu pedido" })).toBeVisible();

    await completarCheckoutInvitado(page, {
      nombre: "Invitado E2E",
      telefono: "987654321",
      email: emailUnico("invitado"),
      modalidad: "RECOJO",
    });

    await expect(page).toHaveURL(/\/pedido\/confirmacion\?codigo=RAIZ-/);
    await expect(page.getByText(/RAIZ-[A-Z0-9]{6}/)).toBeVisible();

    // El carrito quedó vacío tras confirmar el pedido.
    await page.goto("/carrito");
    await expect(page.getByText("Tu carrito está vacío")).toBeVisible();
  });

  test("/checkout conserva compatibilidad y redirige al carrito", async ({
    page,
  }) => {
    await elegirPrimeraSede(page);
    await expect(page).toHaveURL("/");

    await page.goto("/checkout");

    await expect(page).toHaveURL("/carrito");
    await expect(page.getByText("Tu carrito está vacío")).toBeVisible();
  });

  test("modalidad DELIVERY sin dirección no permite confirmar ni llama al backend", async ({
    page,
  }) => {
    const llamadasAPedidos = [];
    page.on("request", (req) => {
      if (req.method() === "POST" && req.url().includes("/api/pedidos")) {
        llamadasAPedidos.push(req.url());
      }
    });

    await elegirPrimeraSede(page);
    await agregarProductoDisponible(page);
    await page.goto("/carrito");

    await page.getByPlaceholder("Juan Pérez").fill("Invitado Delivery");
    await page.getByPlaceholder("987 654 321").fill("987654321");
    await page.getByPlaceholder("tucorreo@ejemplo.com").fill(emailUnico("delivery"));
    await page.getByText("Delivery a domicilio").click();
    // Dirección deliberadamente vacía.
    await page.getByRole("button", { name: "Continuar al pago" }).click();

    await expect(page.getByText("La dirección de entrega es obligatoria")).toBeVisible();
    await expect(page).toHaveURL("/carrito");
    expect(llamadasAPedidos).toEqual([]);
  });
});
