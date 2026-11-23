// =============================================================================
// e2e/fase3-pago-tardio.spec.js
// Pago tardío (V18a): un pago aprobado DESPUÉS de cancelarse el pedido se devuelve automáticamente. Backend y frontend
// reales. El pago tardío se simula con la ruta de desarrollo confirmar-pago (crea un pago «dev-…» y lo confirma por la
// misma lógica que el webhook); el reembolso usa la pasarela SIMULADA. Datos propios: un cliente registrado por API y
// su pedido en la sede sembrada 1.
// =============================================================================
import { test, expect } from "@playwright/test";
import { BACKEND_URL, forzarPagoConfirmado, login, registrarClienteApi } from "./helpers";

test.describe("Pago tardío (V18a)", () => {
  test("el cliente cancela sin pagar, el pago llega tarde y se le devuelve automáticamente", async ({ page, request }) => {
    const cliente = await registrarClienteApi(request, "pago-tardio");
    const platillos = await (await request.get(`${BACKEND_URL}/platillos?sede_id=1`)).json();
    const producto = platillos.find((p) => p.nombre === "Puca Picante");
    const crear = await request.post(`${BACKEND_URL}/pedidos`, {
      headers: { Authorization: `Bearer ${cliente.token}` },
      data: { sede_id: 1, modalidad: "RECOJO", items: [{ producto_id: producto.id, cantidad: 1 }] },
    });
    const pedido = await crear.json();
    const cancelar = await request.post(`${BACKEND_URL}/pedidos/${pedido.id}/cancelar-cliente`, {
      headers: { Authorization: `Bearer ${cliente.token}` },
    });
    expect(cancelar.ok()).toBeTruthy();

    // El pago se aprueba DESPUÉS de la cancelación: el pedido no revive y el dinero se devuelve.
    await forzarPagoConfirmado(request, pedido.id);

    await login(page, cliente);
    await page.waitForURL("/");
    await page.goto(`/pedido/${encodeURIComponent(pedido.codigo)}/seguimiento`);
    await expect(page.locator('[data-aviso-devolucion="DEVUELTA"]')).toContainText("Tu pedido fue cancelado y tu pago se devolvió.");
    await expect(page.getByRole("button", { name: "Cancelar pedido" })).toHaveCount(0);

    // El comprobante muestra el sello REEMBOLSADO (y no la leyenda de «pago pendiente de devolución»).
    await page.getByRole("link", { name: "Ver comprobante" }).click();
    await expect(page.locator("[data-sello-reembolsado]")).toHaveText("REEMBOLSADO");
    await expect(page.locator("[data-comprobante-pendiente-devolucion]")).toHaveCount(0);
  });
});
