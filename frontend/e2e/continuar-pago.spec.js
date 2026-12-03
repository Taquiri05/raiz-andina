import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";
import { BACKEND_URL, avanzarEstadoPedido, cabeceraSuperAdmin, crearPedidoDeSede, forzarPagoConfirmado } from "./helpers";

test("el invitado retoma su PagoEfectivo sin enviar otro cobro", async ({ page, request }) => {
  const pedido = await crearPedidoDeSede(request, 1);
  const token = pedido.token_seguimiento;
  await page.addInitScript(({ codigo, credencial }) => {
    localStorage.setItem("raiz-andina:seguimiento:" + codigo, credencial);
  }, { codigo: pedido.codigo, credencial: token });

  // El proveedor es simulado para este escenario. El código y token son los del pedido aislado.
  await page.route("**/api/pedidos/estado/" + pedido.codigo, async (ruta) => {
    const respuesta = await ruta.fetch();
    expect(respuesta.ok()).toBeTruthy();
    await ruta.fulfill({ response: respuesta, json: {
      ...await respuesta.json(), ultimo_pago: { estado: "PENDIENTE", metodo: "PAGOEFECTIVO" },
    } });
  });
  let tickets = 0;
  await page.route("**/api/pedidos/" + pedido.id + "/pagos/instrucciones", async (ruta) => {
    tickets++;
    expect(ruta.request().headers()["x-seguimiento-token"]).toBe(token);
    await ruta.fulfill({ json: { instrucciones_pago: {
      url: "https://www.mercadopago.com.pe/payments/ticket-e2e", referencia: "TEST-CIP",
    } } });
  });
  const cobros = [];
  page.on("request", (req) => {
    if (req.method() === "POST" && req.url().endsWith("/pagos")) cobros.push(req.url());
  });

  await page.goto("/pedido/" + pedido.codigo + "/seguimiento");
  await page.getByRole("button", { name: "Ver instrucciones", exact: true }).click();
  await page.reload();
  await page.getByRole("button", { name: "Recuperar instrucciones" }).click();
  await expect(page.getByText("TEST-CIP")).toBeVisible();
  expect(tickets).toBe(1);
  expect(cobros).toEqual([]);
});

test("el invitado descarga la constancia tras la entrega y después de recargar", async ({ page, request }) => {
  const pedido = await crearPedidoDeSede(request, 1);
  await forzarPagoConfirmado(request, pedido.id);
  const staff = (await cabeceraSuperAdmin(request)).Authorization.replace("Bearer ", "");
  for (const estado of ["EN_PREPARACION", "LISTO", "ENTREGADO"]) {
    await avanzarEstadoPedido(request, staff, pedido.id, estado);
  }

  // Emula la entrega inicial del token por checkout una sola vez.
  await page.goto("/");
  await page.evaluate(({ codigo, token_seguimiento }) => {
    localStorage.setItem("raiz-andina:seguimiento:" + codigo, token_seguimiento);
  }, pedido);
  await page.goto("/pedido/" + pedido.codigo + "/seguimiento");
  await expect(page.getByRole("link", { name: "Ver comprobante" })).toBeVisible();
  await page.reload();
  await page.getByRole("link", { name: "Ver comprobante" }).click();
  const descarga = page.waitForEvent("download");
  await page.getByRole("button", { name: "Descargar PDF" }).click();
  expect((await descarga).suggestedFilename()).toMatch(/^comprobante-RA-.*[.]pdf$/);
});

test("dos solicitudes simultáneas de checkout recuperan un solo pedido", async ({ request }) => {
  const platillos = await (await request.get(BACKEND_URL + "/platillos?sede_id=1")).json();
  const producto = platillos.find(({ nombre }) => nombre === "Puca Picante");
  const clave = randomUUID();
  const checkout = {
    headers: { "Idempotency-Key": clave },
    data: {
      sede_id: 1, modalidad: "RECOJO", items: [{ producto_id: producto.id, cantidad: 1 }],
      invitado_nombre: "Invitado idempotencia", invitado_telefono: "987000111",
      invitado_email: clave + "@example.test",
    },
  };
  const respuestas = await Promise.all([
    request.post(BACKEND_URL + "/pedidos", checkout),
    request.post(BACKEND_URL + "/pedidos", checkout),
  ]);
  for (const respuesta of respuestas) expect(respuesta.status()).toBe(201);
  const [a, b] = await Promise.all(respuestas.map((respuesta) => respuesta.json()));
  expect(a.id).toBe(b.id);
  expect(a.codigo).toBe(b.codigo);
  expect(a.token_seguimiento).toBe(b.token_seguimiento);
});
