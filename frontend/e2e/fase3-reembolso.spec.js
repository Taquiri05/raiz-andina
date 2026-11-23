// =============================================================================
// e2e/fase3-reembolso.spec.js
// Reembolso de pagos (HU-30) y cancelación del cliente con reembolso automático (HU-24 CA2).
// Backend y frontend reales. El pago online de prueba lo crea la ruta de desarrollo confirmar-pago (id «dev-…»):
// el reembolso usa la pasarela SIMULADA, así que no toca Mercado Pago. Datos propios (un cliente registrado por
// API y su pedido en la sede sembrada 1); no se crean sedes ni se tocan cuentas sembradas.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { BACKEND_URL, cabeceraSuperAdmin, forzarPagoConfirmado, login, loginPorApi, registrarClienteApi } from "./helpers";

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

async function enTableroDeCocina(request, pedidoId) {
  const token = await loginPorApi(request, { email: "cocina.sede1@raizandina.pe", password: "Cocina123!" });
  const lista = await (await request.get(`${BACKEND_URL}/cocina/pedidos`, { headers: { Authorization: `Bearer ${token}` } })).json();
  return lista.some((p) => p.id === pedidoId);
}

async function verComprobanteReembolsado(browser, cliente, pedido) {
  const contexto = await browser.newContext();
  const paginaCliente = await contexto.newPage();
  try {
    await login(paginaCliente, cliente);
    await paginaCliente.waitForURL("/");
    await paginaCliente.goto(`/pedido/${encodeURIComponent(pedido.codigo)}/comprobante`);
    await expect(paginaCliente.locator("[data-sello-reembolsado]")).toHaveText("REEMBOLSADO");
    // La fecha del reembolso, en formato de 12 horas (hora de Lima).
    await expect(paginaCliente.getByText("Fecha de reembolso")).toBeVisible();
    await expect(paginaCliente.getByText(/\d{2}\/\d{2}\/\d{4}, \d{1,2}:\d{2} [ap]\. m\./).first()).toBeVisible();
  } finally {
    await contexto.close();
  }
}

test.describe("Reembolso (HU-30) y cancelación con reembolso (HU-24)", () => {
  test("el administrador reembolsa un pedido pagado en Recibido desde el panel", async ({ page, request, browser }) => {
    const cliente = await registrarClienteApi(request, "reembolso-admin");
    const pedido = await crearPedidoPagado(request, cliente.token);
    expect(await enTableroDeCocina(request, pedido.id)).toBe(true);

    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/pedidos");
    const fila = page.locator(`[data-codigo="${pedido.codigo}"]`);
    await expect(fila).toBeVisible();
    await fila.getByRole("button", { name: "Ver" }).click();

    await page.getByRole("button", { name: "Reembolsar" }).click();
    await expect(page.getByText("El pedido se cancelará porque todavía no fue entregado.")).toBeVisible();
    await page.getByLabel("Motivo (opcional)").fill("Reclamo de prueba E2E");
    await page.getByRole("button", { name: "Confirmar reembolso" }).click();
    const hecho = page.locator("[data-reembolso-hecho]");
    await expect(hecho).toContainText("Pago reembolsado");
    await expect(hecho).toContainText("El pedido quedó cancelado.");
    await hecho.getByRole("button", { name: "Cerrar" }).click();

    // El pago queda Reembolsado y el pedido Cancelado; desaparece del tablero de cocina.
    await expect(fila).toContainText("Cancelado");
    await expect(fila).toContainText("Reembolsado");
    expect(await enTableroDeCocina(request, pedido.id)).toBe(false);

    // Auditoría (RN-16): queda registrada la acción REEMBOLSAR sobre el pago, con el motivo.
    const auditoria = await (
      await request.get(`${BACKEND_URL}/admin/auditoria?entidad=pagos&per_page=20`, { headers: await cabeceraSuperAdmin(request) })
    ).json();
    const registro = auditoria.items.find((f) => f.accion === "REEMBOLSAR" && f.datos_despues?.motivo === "Reclamo de prueba E2E");
    expect(registro, "debe existir la auditoría del reembolso").toBeTruthy();
    expect(registro.datos_despues.estado_pedido_previo).toBe("RECIBIDO");

    // El comprobante del cliente muestra el sello REEMBOLSADO con la fecha en formato de 12 horas.
    await verComprobanteReembolsado(browser, cliente, pedido);
  });
});
