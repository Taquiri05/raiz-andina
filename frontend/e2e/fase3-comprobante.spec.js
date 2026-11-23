// =============================================================================
// e2e/fase3-comprobante.spec.js
// Comprobante digital de pago (HU-29, RF-PAG-05). Backend y frontend reales.
// Un cliente propio (registrado por API) con un pedido pagado en la sede sembrada 1: no crea sedes ni
// toca cuentas sembradas. El pago online se crea con la ruta de desarrollo /api/dev/.../confirmar-pago,
// que usa la misma confirmación que el webhook (número de comprobante incluido).
// =============================================================================
import { test, expect } from "@playwright/test";
import { BACKEND_URL, forzarPagoConfirmado, login, registrarClienteApi } from "./helpers";
import fs from "node:fs";

async function crearPedidoPagado(request, token) {
  const platillos = await (await request.get(`${BACKEND_URL}/platillos?sede_id=1`)).json();
  const producto = platillos.find((p) => p.nombre === "Puca Picante");
  const crear = await request.post(`${BACKEND_URL}/pedidos`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { sede_id: 1, modalidad: "RECOJO", items: [{ producto_id: producto.id, cantidad: 2 }] },
  });
  if (!crear.ok()) throw new Error(`No se pudo crear el pedido: ${crear.status()} ${await crear.text()}`);
  const pedido = await crear.json();
  await forzarPagoConfirmado(request, pedido.id);
  return pedido;
}

test.describe("Comprobante digital (HU-29)", () => {
  test("el cliente ve «Ver comprobante» en el seguimiento y en Mi cuenta, abre la vista y descarga el PDF", async ({ page, request }) => {
    const cliente = await registrarClienteApi(request, "comprobante");
    const pedido = await crearPedidoPagado(request, cliente.token);

    await login(page, cliente);
    await page.waitForURL("/");

    // Seguimiento del pedido: botón visible porque el pago está confirmado.
    await page.goto(`/pedido/${encodeURIComponent(pedido.codigo)}/seguimiento`);
    const verDesdeSeguimiento = page.getByRole("link", { name: "Ver comprobante" });
    await expect(verDesdeSeguimiento).toBeVisible();

    // Historial de Mi cuenta: el pedido pagado también lo ofrece.
    await page.goto("/mi-cuenta");
    const fila = page.locator(`[data-pedido="${pedido.codigo}"]`);
    await expect(fila.getByRole("link", { name: "Ver comprobante" })).toBeVisible();

    // La vista del comprobante con los datos y la leyenda de constancia interna.
    await fila.getByRole("link", { name: "Ver comprobante" }).click();
    await expect(page).toHaveURL(new RegExp(`/pedido/${pedido.codigo}/comprobante$`));
    const numero = (await page.locator("[data-comprobante-numero]").innerText()).trim();
    expect(numero).toMatch(/^RA-\d{4}-\d{8}$/);
    await expect(page.getByText(pedido.codigo).first()).toBeVisible();
    // La fecha de pago se muestra en 12 horas y en hora de Lima: "09/11/2026, 9:05 p. m.".
    await expect(page.getByText(/\d{2}\/\d{2}\/\d{4}, \d{1,2}:\d{2} [ap]\. m\./)).toBeVisible();
    await expect(page.getByText("Puca Picante")).toBeVisible();
    await expect(page.locator("[data-comprobante-leyenda]")).toContainText("No es un comprobante de pago electrónico SUNAT");

    // Descarga del PDF con las cabeceras de autenticación (blob).
    const [descarga] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Descargar PDF" }).click(),
    ]);
    expect(descarga.suggestedFilename()).toBe(`comprobante-${numero}.pdf`);
    const ruta = await descarga.path();
    const cabecera = fs.readFileSync(ruta).subarray(0, 4).toString("latin1");
    expect(cabecera).toBe("%PDF");
  });

  test("un pedido sin pago confirmado no tiene comprobante y la pantalla lo explica", async ({ page, request }) => {
    const cliente = await registrarClienteApi(request, "comprobante-sin");
    const platillos = await (await request.get(`${BACKEND_URL}/platillos?sede_id=1`)).json();
    const producto = platillos.find((p) => p.nombre === "Puca Picante");
    const crear = await request.post(`${BACKEND_URL}/pedidos`, {
      headers: { Authorization: `Bearer ${cliente.token}` },
      data: { sede_id: 1, modalidad: "RECOJO", items: [{ producto_id: producto.id, cantidad: 1 }] },
    });
    const pedido = await crear.json();

    await login(page, cliente);
    await page.waitForURL("/");
    await page.goto(`/pedido/${encodeURIComponent(pedido.codigo)}/comprobante`);
    await expect(page.locator("[data-comprobante-no-disponible]")).toContainText("No hay comprobante disponible");
  });
});
