// =============================================================================
// e2e/paso12-kds-cocina.spec.js
// Tablero de cocina / KDS en tiempo real (RF-KDS-01 a 05, HU-31/32).
// Corre contra el backend y el frontend reales, usando las cuentas semilla
// de backend/seed.py (cocina.sede{1,2,3}@raizandina.pe).
//
// Culqi todavía no tiene cuenta real (Paso 11 sigue pendiente), así que no
// hay forma de llegar a estado_pago=CONFIRMADO desde un flujo real de pago.
// Estos specs fuerzan ese estado con POST /api/dev/pedidos/:id/confirmar-pago
// — un atajo que solo existe fuera de "production" (ver
// backend/app/routes/dev_routes.py) y que replica exactamente los eventos
// de Socket.IO de un pago real, para poder probar el tablero de verdad.
//
// Cada test es independiente: crea su propio pedido con `crearPedidoDeSede`
// en vez de reutilizar uno de otro test.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import {
  avanzarEstadoPedido,
  crearPedidoDeSede,
  forzarPagoConfirmado,
  login,
  loginPorApi,
} from "./helpers";

const COLUMNAS = ["Recibido", "En preparación", "Listo"];

test.describe("Paso 12 — Tablero de cocina (KDS)", () => {
  test("1. COCINA inicia sesión y el tablero carga sus columnas", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.COCINA_1);
    await expect(page).toHaveURL("/cocina");

    for (const titulo of COLUMNAS) {
      await expect(page.getByRole("heading", { name: titulo })).toBeVisible();
    }
  });

  test("2. un pedido recién pagado aparece en Recibido sin recargar (evento de socket)", async ({
    page,
    request,
  }) => {
    const cuenta = CUENTAS_SEMILLA.COCINA_2;
    await login(page, cuenta);
    await expect(page).toHaveURL("/cocina");
    // El tablero ya cargó (fetch inicial) antes de que este pedido exista, y
    // el socket ya está unido a la room de la sede (para que el evento de
    // abajo no se pierda por una carrera con la conexión).
    await expect(page.getByRole("heading", { name: "Recibido" })).toBeVisible();
    await expect(page.getByText("En vivo")).toBeVisible();

    const pedido = await crearPedidoDeSede(request, cuenta.sedeId);
    await expect(page.locator(`[data-codigo="${pedido.codigo}"]`)).not.toBeVisible();

    await forzarPagoConfirmado(request, pedido.id);

    // Sin page.reload(): si aparece, fue por el evento `nuevo_pedido`, no
    // por el fetch inicial (que ya había corrido sin este pedido).
    const tarjeta = page.locator(`[data-codigo="${pedido.codigo}"]`);
    await expect(tarjeta).toBeVisible();
    await expect(tarjeta).toContainText("Recojo en sede");
  });

  test("3. avanzar un pedido lo mueve a En preparación y el backend lo confirma", async ({
    page,
    request,
  }) => {
    const cuenta = CUENTAS_SEMILLA.COCINA_2;
    await login(page, cuenta);
    await expect(page).toHaveURL("/cocina");
    await expect(page.getByText("En vivo")).toBeVisible();

    const pedido = await crearPedidoDeSede(request, cuenta.sedeId);
    await forzarPagoConfirmado(request, pedido.id);

    const tarjeta = page.locator(`[data-codigo="${pedido.codigo}"]`);
    await expect(tarjeta).toBeVisible();
    await tarjeta.getByRole("button", { name: "Empezar preparación" }).click();

    // Se movió de columna en la UI (ya no ofrece "Empezar preparación").
    await expect(tarjeta.getByRole("button", { name: "Marcar listo" })).toBeVisible();

    // El backend de verdad confirmó el cambio (no solo optimismo de UI).
    const respuesta = await request.get(`http://localhost:5000/api/cocina/pedidos`, {
      headers: { Authorization: `Bearer ${await tokenDe(page)}` },
    });
    const pedidos = await respuesta.json();
    const actualizado = pedidos.find((p) => p.id === pedido.id);
    expect(actualizado.estado).toBe("EN_PREPARACION");
  });

  test("4. Cocina no tiene forma de marcar un pedido como Entregado desde esta UI", async ({
    page,
    request,
  }) => {
    const cuenta = CUENTAS_SEMILLA.COCINA_3;
    await login(page, cuenta);
    await expect(page).toHaveURL("/cocina");
    await expect(page.getByText("En vivo")).toBeVisible();

    const pedido = await crearPedidoDeSede(request, cuenta.sedeId);
    await forzarPagoConfirmado(request, pedido.id);

    const tarjeta = page.locator(`[data-codigo="${pedido.codigo}"]`);
    await tarjeta.getByRole("button", { name: "Empezar preparación" }).click();
    await tarjeta.getByRole("button", { name: "Marcar listo" }).click();

    // Llegó a Listo (última columna de este paso) y no ofrece ningún botón
    // para avanzar más — "Entregado" es RF-KDS-06, del Paso 13.
    await expect(page.getByRole("heading", { name: "Listo" })).toBeVisible();
    await expect(tarjeta.getByRole("button")).toHaveCount(0);
    await expect(page.getByRole("button", { name: /entregado/i })).toHaveCount(0);
  });

  test("5. Cocina de otra sede nunca ve el pedido de una sede ajena", async ({ page, request }) => {
    const pedido = await crearPedidoDeSede(request, CUENTAS_SEMILLA.COCINA_1.sedeId);
    await forzarPagoConfirmado(request, pedido.id);

    await login(page, CUENTAS_SEMILLA.COCINA_2);
    await expect(page).toHaveURL("/cocina");
    await expect(page.getByRole("heading", { name: "Recibido" })).toBeVisible();

    await expect(page.locator(`[data-codigo="${pedido.codigo}"]`)).not.toBeVisible();
  });

  test("6. tras reconectar, KDS resincroniza el estado perdido desde la API", async ({
    page,
    request,
  }) => {
    const cuenta = CUENTAS_SEMILLA.COCINA_1;
    const pedido = await crearPedidoDeSede(request, cuenta.sedeId);
    await forzarPagoConfirmado(request, pedido.id);

    await login(page, cuenta);
    await expect(page).toHaveURL("/cocina");
    const tarjeta = page.locator(`[data-codigo="${pedido.codigo}"]`);
    await expect(tarjeta).toBeVisible();
    await expect(page.getByText("En vivo")).toBeVisible();

    await page.context().setOffline(true);
    await page.waitForTimeout(500);
    const token = await loginPorApi(request, cuenta);
    await avanzarEstadoPedido(request, token, pedido.id, "EN_PREPARACION");

    await page.context().setOffline(false);
    await expect(tarjeta.getByRole("button", { name: "Marcar listo" })).toBeVisible({
      timeout: 12_000,
    });
  });
});

/** Token de acceso guardado por authStore (persist en localStorage), para
 * verificar el estado real en el backend además de lo que muestra la UI. */
async function tokenDe(page) {
  return page.evaluate(() => {
    const bruto = window.localStorage.getItem("auth-storage");
    return bruto ? JSON.parse(bruto).state.accessToken : null;
  });
}
