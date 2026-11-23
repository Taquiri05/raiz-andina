// =============================================================================
// e2e/fase3-cancelacion-cliente.spec.js
// Cancelación del cliente con reembolso automático (HU-24 CA2). Backend y frontend reales; el pago online de
// prueba lo crea la ruta de desarrollo confirmar-pago (id «dev-…», reembolso simulado). Datos propios: un cliente
// registrado por API y su pedido en la sede sembrada 1.
// =============================================================================
import { test, expect } from "@playwright/test";
import { BACKEND_URL, forzarPagoConfirmado, login, registrarClienteApi } from "./helpers";

async function crearPedidoPagado(request, token) {
  const platillos = await (await request.get(`${BACKEND_URL}/platillos?sede_id=1`)).json();
  const producto = platillos.find((p) => p.nombre === "Puca Picante");
  const crear = await request.post(`${BACKEND_URL}/pedidos`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { sede_id: 1, modalidad: "RECOJO", items: [{ producto_id: producto.id, cantidad: 1 }] },
  });
  if (!crear.ok()) throw new Error(`No se pudo crear el pedido: ${crear.status()} ${await crear.text()}`);
  const pedido = await crear.json();
  await forzarPagoConfirmado(request, pedido.id);
  return pedido;
}

test.describe("Cancelación del cliente con reembolso (HU-24)", () => {
  test("el cliente cancela un pedido pagado en Recibido y recibe el reembolso", async ({ page, request }) => {
    const cliente = await registrarClienteApi(request, "reembolso-cliente");
    const pedido = await crearPedidoPagado(request, cliente.token);

    await login(page, cliente);
    await page.waitForURL("/");
    await page.goto(`/pedido/${encodeURIComponent(pedido.codigo)}/seguimiento`);
    await page.getByRole("button", { name: "Cancelar pedido" }).click();
    await expect(page.locator("[data-aviso-reembolso]")).toContainText("Se reembolsará el monto pagado.");
    await page.getByRole("button", { name: "Sí, cancelar pedido" }).click();
    await expect(page.locator("[data-pedido-cancelado]")).toContainText("Pedido cancelado. Tu reembolso fue procesado.");
    await page.locator("[data-pedido-cancelado]").getByRole("button", { name: "Cerrar" }).click();

    // El seguimiento ya no ofrece cancelar y el comprobante muestra REEMBOLSADO.
    await expect(page.getByRole("button", { name: "Cancelar pedido" })).toHaveCount(0);
    await page.getByRole("link", { name: "Ver comprobante" }).click();
    await expect(page.locator("[data-sello-reembolsado]")).toHaveText("REEMBOLSADO");
    await expect(page.getByText("Fecha de reembolso")).toBeVisible();
  });
});
