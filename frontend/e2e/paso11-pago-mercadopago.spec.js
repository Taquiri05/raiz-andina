// =============================================================================
// e2e/paso11-pago-mercadopago.spec.js
// Pago con Mercado Pago + confirmación + seguimiento en tiempo real
// (RF-PAG-01, RF-PED-05, HU-26/HU-27). Corre contra el backend y el frontend
// reales, con las credenciales TEST- reales de Mercado Pago guardadas en
// backend/.env — no se mockea la API de Mercado Pago.
//
// Lo que SÍ se ajusta (documentado, tal como pide el Paso 11): el Card
// Payment Brick de `@mercadopago/sdk-react` no llega a inicializar su iframe
// de Secure Fields bajo el Chromium que lanza Playwright — mismo resultado
// en el dev server y en un build de producción (`vite preview`), y con o sin
// `customization` en el Brick, lo que descarta un bug de integración: el
// mismo SDK, en el mismo navegador, SÍ completa una tokenización de Yape
// (`mp.yape().create()`, que no usa iframe) contra la API real y recibe de
// vuelta un rechazo genuino de Mercado Pago. Como el iframe de tarjeta nunca
// llega a pintar sus campos, no hay forma de llenarlo por UI en este
// entorno; estos specs tokenizan la tarjeta de prueba directamente contra
// `POST /v1/card_tokens` (real, no mockeado — helpers.tokenizarTarjetaMercadoPago)
// y mandan el mismo `token_pago` que el Brick le pasaría a
// `PagoPedidoPage.handleSubmitTarjeta` directo a `POST /pedidos/:id/pagos`.
// Todo lo demás (creación del pedido, el backend, el blindaje de monto del
// Paso 11, la pantalla de seguimiento y Socket.IO) se ejercita real y por UI.
//
// La confirmación del pago (PENDIENTE -> CONFIRMADO) usa el endpoint
// dev-only `POST /api/dev/pedidos/:id/confirmar-pago` (el mismo atajo del
// Paso 12): en este entorno no hay una URL pública a la que Mercado Pago
// pueda mandar el webhook real, así que no hay forma de recibirlo de verdad.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import {
  elegirPrimeraSede,
  agregarProductoDisponible,
  completarCheckoutInvitado,
  emailUnico,
  tokenizarTarjetaMercadoPago,
  pagarConTarjeta,
  forzarPagoConfirmado,
  loginPorApi,
  avanzarEstadoPedido,
  BACKEND_URL,
  MP_PUBLIC_KEY_TEST,
  MOTIVO_SIN_CLAVE_MP,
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

const MAX_INTENTOS_RECHAZO = 3;

/**
 * Paga con la tarjeta de prueba FUND (rechazo esperado:
 * `cc_rejected_insufficient_amount`) hasta obtener un pago FALLIDO.
 *
 * Por qué hay reintento: el sandbox de Mercado Pago es INTERMITENTE con esta
 * tarjeta. Hallazgo del 30/09/2026: en varias corridas seguidas respondió
 * `status: in_process / status_detail: pending_contingency` (verificado con
 * GET /v1/payments/{id}) en vez de `rejected`, y luego volvió a rechazar con
 * normalidad. No es un bug del backend: un pago `in_process` queda PENDIENTE
 * a propósito, porque podría resolverse después por webhook (RF-PAG-01). El
 * mapeo rejected -> FALLIDO / in_process -> PENDIENTE / approved -> PENDIENTE
 * hasta el webhook está garantizado sin red por
 * backend/tests/unit/test_mercadopago_mapeo_estados.py; este E2E solo
 * necesita llegar a un FALLIDO real para probar la pantalla de "Pago fallido"
 * y el reintento, así que, si el sandbox responde PENDIENTE, crea otro
 * intento sobre el MISMO pedido (HU-26 CA3), hasta MAX_INTENTOS_RECHAZO veces.
 * Cada intento necesita un token de tarjeta nuevo (son de un solo uso).
 */
async function pagarConTarjetaRechazada(request, pedido) {
  const estados = [];
  for (let intento = 1; intento <= MAX_INTENTOS_RECHAZO; intento++) {
    const token = await tokenizarTarjetaMercadoPago(request, "FUND");
    const pago = await pagarConTarjeta(request, pedido.id, { token, monto: pedido.total });
    estados.push(pago.estado);
    if (pago.estado === "FALLIDO") return pago;
  }
  throw new Error(
    `Mercado Pago no rechazó la tarjeta FUND en ${MAX_INTENTOS_RECHAZO} intentos ` +
      `(estados: ${estados.join(", ")}). Sandbox caído o cambió de comportamiento.`
  );
}

test.describe("Paso 11 — Pago con Mercado Pago y seguimiento en tiempo real", () => {
  // Los specs @mp tokenizan tarjetas contra la API de pruebas de Mercado Pago: sin la clave pública de prueba se omiten
  // con aviso (el resto de la suite no la necesita). Con la variable definida corren como siempre.
  test.beforeEach(({}, testInfo) => {
    test.skip(testInfo.title.includes("@mp") && !MP_PUBLIC_KEY_TEST, MOTIVO_SIN_CLAVE_MP);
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
    await expect(page.getByText(codigo)).toBeVisible();
    await expect(page.getByText(montoVisible(pedido.total))).toBeVisible();

    // Tokeniza y paga (ver nota del archivo: bypassea solo el iframe del Brick).
    const token = await tokenizarTarjetaMercadoPago(request, "APRO");
    const pago = await pagarConTarjeta(request, pedido.id, { token, monto: pedido.total });
    expect(pago.estado).toBe("PENDIENTE"); // Mercado Pago confirma vía webhook, no en la respuesta inmediata.

    await page.goto(`/pedido/${referencia.codigo}/seguimiento`);
    await expect(page.getByText("En vivo")).toBeVisible();
    await expect(page.getByText("Pago pendiente")).toBeVisible();

    // Simula la confirmación (ver nota del archivo: sin webhook real posible acá).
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

    const pago = await pagarConTarjetaRechazada(request, pedido);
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

    const token = await tokenizarTarjetaMercadoPago(request, "APRO");
    await pagarConTarjeta(request, pedido.id, { token, monto: pedido.total });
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
