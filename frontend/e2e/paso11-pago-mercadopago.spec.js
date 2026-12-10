// Pago con tarjeta simulada, confirmación y seguimiento sobre Flask y Socket.IO.
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import {
  elegirPrimeraSede,
  agregarProductoDisponible,
  completarCheckoutInvitado,
  emailUnico,
  pagarConTarjeta,
  forzarPagoConfirmado,
  loginPorApi,
  avanzarEstadoPedido,
  BACKEND_URL,
} from "./helpers";

/** Completa el pedido y recupera el token local del invitado. */
async function crearPedidoPorCheckout(page, { nombre = "Cliente E2E Pago" } = {}) {
  await elegirPrimeraSede(page);
  await agregarProductoDisponible(page);
  await page.goto("/carrito");
  await completarCheckoutInvitado(page, {
    nombre,
    telefono: "987654321",
    email: emailUnico("pago"),
    modalidad: "RECOJO",
  });
  await expect(page).toHaveURL(/\/pedido\/confirmacion\?codigo=RAIZ-/);
  const codigoTexto = await page.getByText(/RAIZ-[A-Z0-9]{6}/).textContent();
  const codigo = codigoTexto.trim();
  return {
    codigo,
    tokenSeguimiento: await page.evaluate((key) => localStorage.getItem(key), `raiz-andina:seguimiento:${codigo}`),
  };
}

async function obtenerPedidoPorCodigo(request, referencia) {
  const respuesta = await request.get(`${BACKEND_URL}/pedidos/estado/${referencia.codigo}`, {
    headers: { "X-Seguimiento-Token": referencia.tokenSeguimiento },
  });
  expect(respuesta.ok()).toBeTruthy();
  return respuesta.json();
}

/** `formatearPrecio` usa Intl.NumberFormat, que separa "S/" del monto con un
 * espacio de no separación (U+00A0) — un regex evita depender de si
 * Playwright lo normaliza como un espacio comun. */
function montoVisible(total) {
  return new RegExp(`S\\/\\s*${total.toFixed(2).replace(".", "\\.")}`);
}

test.use({ serviceWorkers: "block" });

test.describe("Paso 11 — Pago simulado y seguimiento en tiempo real", () => {
  test.beforeEach(async ({ context }) => {
    const esLocal = (url) => ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
    await context.route("**/*", (route) =>
      esLocal(new URL(route.request().url())) ? route.continue() : route.abort(),
    );
    await context.routeWebSocket((url) => !esLocal(url), (socket) => socket.close());
  });

  test("@mp 1. flujo feliz: tarjeta aprobada llega a seguimiento con el pago CONFIRMADO", async ({
    page,
    request,
  }) => {
    const referencia = await crearPedidoPorCheckout(page, { nombre: "Cliente Aprobado" });
    const pedido = await obtenerPedidoPorCodigo(request, referencia);

    // "Pagar ahora" navega a /checkout/pago con el monto exacto del pedido.
    await page.getByRole("button", { name: "Pagar ahora" }).click();
    await expect(page).toHaveURL(/\/checkout\/pago\?codigo=RAIZ-/);
    await expect(page.getByText(referencia.codigo)).toBeVisible();
    await expect(page.getByText(montoVisible(pedido.total))).toBeVisible();

    const pago = await pagarConTarjeta(request, pedido.id, {
      token: "e2e-pendiente", monto: pedido.total, tokenSeguimiento: referencia.tokenSeguimiento,
    });
    expect(pago.estado).toBe("PENDIENTE"); // Mercado Pago confirma vía webhook, no en la respuesta inmediata.

    await page.goto(`/pedido/${referencia.codigo}/seguimiento`);
    await expect(page.getByText("En vivo")).toBeVisible();
    await expect(page.getByText("Pago pendiente")).toBeVisible();

    // Publica la confirmación mediante el endpoint local de soporte.
    await forzarPagoConfirmado(request, pedido.id);

    // Sin reload: si aparece, fue por el evento de Socket.IO `pedido_actualizado`.
    // (el badge de estado y el paso del stepper repiten el mismo texto, de ahí `.first()`).
    await expect(page.getByText("Pago confirmado")).toBeVisible();
    await expect(page.getByText("Recibido", { exact: true }).first()).toBeVisible();
  });

  test("@mp 2. tarjeta rechazada: error claro y reintento sin recrear el pedido", async ({
    page,
    request,
  }) => {
    const referencia = await crearPedidoPorCheckout(page, { nombre: "Cliente Rechazado" });
    const pedido = await obtenerPedidoPorCodigo(request, referencia);

    await page.getByRole("button", { name: "Pagar ahora" }).click();
    await expect(page).toHaveURL(/\/checkout\/pago\?codigo=RAIZ-/);

    const pago = await pagarConTarjeta(request, pedido.id, {
      token: "e2e-rechazado", monto: pedido.total, tokenSeguimiento: referencia.tokenSeguimiento,
    });
    expect(pago.estado).toBe("FALLIDO");
    expect(pago.codigo_error).toBeTruthy();

    // La pantalla de seguimiento (HU-26 CA3) muestra el fallo y ofrece reintentar.
    await page.goto(`/pedido/${referencia.codigo}/seguimiento`);
    await expect(page.getByText("Pago fallido")).toBeVisible();
    await expect(page.getByText("Tu pago no se pudo confirmar.")).toBeVisible();

    await page.getByRole("button", { name: "Reintentar pago" }).click();
    await expect(page).toHaveURL(/\/checkout\/pago\?codigo=RAIZ-/);
    // Mismo pedido — mismo código y mismo monto, no se creó uno nuevo.
    await expect(page.getByText(referencia.codigo)).toBeVisible();
    await expect(page.getByText(montoVisible(pedido.total))).toBeVisible();
  });

  test("@mp 3. seguimiento en tiempo real: un cambio de estado del pedido se ve sin recargar", async ({
    page,
    request,
  }) => {
    const referencia = await crearPedidoPorCheckout(page, { nombre: "Cliente Seguimiento" });
    const pedido = await obtenerPedidoPorCodigo(request, referencia);

    await pagarConTarjeta(request, pedido.id, {
      token: "e2e-pendiente", monto: pedido.total, tokenSeguimiento: referencia.tokenSeguimiento,
    });
    await forzarPagoConfirmado(request, pedido.id);

    await page.goto(`/pedido/${referencia.codigo}/seguimiento`);
    await expect(page.getByText("En vivo")).toBeVisible();
    await expect(page.getByText("Pago confirmado")).toBeVisible();

    // Cocina avanza el pedido (como en el Paso 12) — sin recargar la pantalla de seguimiento.
    const tokenCocina = await loginPorApi(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await avanzarEstadoPedido(request, tokenCocina, pedido.id, "EN_PREPARACION");

    await expect(page.getByText("En preparación", { exact: true }).first()).toBeVisible();
  });

  test("4. tras reconectar, seguimiento resincroniza un estado perdido", async ({
    page,
    request,
  }) => {
    const referencia = await crearPedidoPorCheckout(page, { nombre: "Cliente Reconexión" });
    const pedido = await obtenerPedidoPorCodigo(request, referencia);
    await forzarPagoConfirmado(request, pedido.id);

    await page.goto(`/pedido/${referencia.codigo}/seguimiento`);
    await expect(page.getByText("En vivo")).toBeVisible();
    await expect(page.getByText("Recibido", { exact: true }).first()).toBeVisible();

    await page.context().setOffline(true);
    await page.waitForTimeout(500);
    const tokenAdmin = await loginPorApi(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await avanzarEstadoPedido(request, tokenAdmin, pedido.id, "EN_PREPARACION");

    await page.context().setOffline(false);
    await expect(page.getByText("En preparación", { exact: true }).first()).toBeVisible({
      timeout: 12_000,
    });
  });
});
