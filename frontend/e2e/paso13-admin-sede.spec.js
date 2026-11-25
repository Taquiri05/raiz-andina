// =============================================================================
// e2e/paso13-admin-sede.spec.js
// Panel de Administrador de Sede (RF-MEN-03/04/05, RF-PED-07, RF-KDS-06).
// Corre contra el backend y el frontend reales, usando las cuentas semilla
// admin.sede{1,2,3}@raizandina.pe de backend/seed.py.
// =============================================================================
import path from "path";
import { fileURLToPath } from "url";
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import {
  login,
  crearPedidoDeSede,
  forzarPagoConfirmado,
  loginPorApi,
  avanzarEstadoPedido,
  BACKEND_URL,
  CLOUDINARY_DISPONIBLE,
  MOTIVO_SIN_CLOUDINARY,
} from "./helpers";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const IMAGEN_PRUEBA = path.resolve(__dirname, "../public/images/anticuchos.jpg");

test.describe("Paso 13 — Panel de Administrador de Sede", () => {
  test("1. ADMIN_SEDE inicia sesión y el panel muestra productos y pedidos de su propia sede", async ({
    page,
  }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos"); // espera a que el login termine antes de navegar a mano
    await page.goto("/admin/sede/productos");

    await expect(page.getByRole("heading", { name: "Productos de la sede" })).toBeVisible();
    await expect(page.locator("[data-producto]").first()).toBeVisible();
    await expect(page.locator('[data-producto="Puca Picante"]')).toBeVisible();

    await page.getByRole("link", { name: "Pedidos" }).click();
    await expect(page.getByRole("heading", { name: "Pedidos de la sede" })).toBeVisible();
  });

  test("2. crear un producto nuevo con imagen lo agrega a la lista", async ({ page }) => {
    test.skip(!CLOUDINARY_DISPONIBLE, MOTIVO_SIN_CLOUDINARY);
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/productos");

    const nombre = `Producto E2E ${Date.now()}`;
    await page.getByRole("button", { name: "Nuevo producto" }).click();
    await page.locator('input[name="nombre"]').fill(nombre);
    await page.getByRole("spinbutton").fill("15.50");
    await page.locator('input[type="file"]').setInputFiles(IMAGEN_PRUEBA);
    await page.getByRole("button", { name: "Crear producto" }).click();

    const tarjeta = page.locator(`[data-producto="${nombre}"]`);
    await expect(tarjeta).toBeVisible();
    await expect(tarjeta.locator("img")).toBeVisible();
  });

  test("3. nombre duplicado en la misma sede muestra un error claro y no crea el producto", async ({
    page,
  }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/productos");

    await page.getByRole("button", { name: "Nuevo producto" }).click();
    await page.locator('input[name="nombre"]').fill("Puca Picante"); // ya sembrado en esta sede
    await page.getByRole("spinbutton").fill("10");
    await page.getByRole("button", { name: "Crear producto" }).click();

    await expect(
      page.getByText("Ya existe un producto con ese nombre en esta sede.")
    ).toBeVisible();

    await page.getByRole("button", { name: "Cerrar diálogo" }).click();
    await expect(page.locator('[data-producto="Puca Picante"]')).toHaveCount(1);
  });

  test("4. marcar un producto como agotado manual se refleja en el panel y en la carta pública", async ({
    page,
  }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/productos");

    const tarjeta = page.locator('[data-producto="Mazamorra de Calabaza"]');
    await expect(tarjeta).toHaveAttribute("data-disponible", "true");
    await tarjeta.getByRole("button", { name: "Marcar agotado: Mazamorra de Calabaza" }).click();
    await expect(tarjeta).toHaveAttribute("data-disponible", "false");
    await expect(tarjeta.getByText("Agotado (manual)")).toBeVisible();

    // Efecto de punta a punta en la carta pública del cliente (RF-MEN-02).
    await page.goto("/elegir-sede");
    await page.getByRole("heading", { name: "Sede 1" }).click();
    const tarjetaPublica = page.locator("[data-disponible]", { hasText: "Mazamorra de Calabaza" });
    await expect(tarjetaPublica).toHaveAttribute("data-disponible", "false");
    await expect(tarjetaPublica.getByText("Agotado")).toBeVisible();

    // Deja el producto como estaba, para no interferir con otras corridas.
    await page.goto("/admin/sede/productos");
    await page
      .locator('[data-producto="Mazamorra de Calabaza"]')
      .getByRole("button", { name: "Marcar disponible: Mazamorra de Calabaza" })
      .click();
    await expect(page.locator('[data-producto="Mazamorra de Calabaza"]')).toHaveAttribute(
      "data-disponible",
      "true"
    );
  });

  test("5. llevar un pedido de LISTO a ENTREGADO con el botón del panel", async ({
    page,
    request,
  }) => {
    const cuenta = CUENTAS_SEMILLA.ADMIN_SEDE_1;
    const pedido = await crearPedidoDeSede(request, cuenta.sedeId);
    await forzarPagoConfirmado(request, pedido.id);
    const token = await loginPorApi(request, cuenta);
    await avanzarEstadoPedido(request, token, pedido.id, "EN_PREPARACION");
    await avanzarEstadoPedido(request, token, pedido.id, "LISTO");

    await login(page, cuenta);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/pedidos");

    const fila = page.locator(`[data-codigo="${pedido.codigo}"]`);
    await expect(fila).toBeVisible();
    await fila.getByRole("button", { name: "Marcar entregado" }).click();
    await expect(fila.getByText("Entregado", { exact: true })).toBeVisible();
    await expect(fila.getByRole("button", { name: "Marcar entregado" })).toHaveCount(0);

    // El backend de verdad confirmó el cambio, no solo la UI.
    const respuesta = await request.get(`${BACKEND_URL}/pedidos/estado/${pedido.codigo}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const actualizado = await respuesta.json();
    expect(actualizado.estado).toBe("ENTREGADO");
  });

  test("6. aislamiento por sede: ADMIN_SEDE de la sede 1 nunca ve productos ni pedidos de la sede 2", async ({
    page,
    request,
  }) => {
    const cuentaSede2 = CUENTAS_SEMILLA.ADMIN_SEDE_2;
    const tokenSede2 = await loginPorApi(request, cuentaSede2);

    const categorias = await (await request.get(`${BACKEND_URL}/categorias?sede_id=${cuentaSede2.sedeId}`)).json();
    const nombreProductoSede2 = `Exclusivo Sede2 ${Date.now()}`;
    const respuestaProducto = await request.post(`${BACKEND_URL}/platillos`, {
      headers: { Authorization: `Bearer ${tokenSede2}` },
      data: { nombre: nombreProductoSede2, precio: 9.9, categoria_id: categorias[0].id },
    });
    expect(respuestaProducto.ok()).toBeTruthy();

    const pedidoSede2 = await crearPedidoDeSede(request, cuentaSede2.sedeId);

    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/productos");

    // Primero confirma que el panel de verdad cargó lo suyo (si no, las
    // aserciones de "no lo veo" de abajo serían ciertas por defecto).
    await expect(page.locator('[data-producto="Puca Picante"]')).toBeVisible();
    await expect(page.locator(`[data-producto="${nombreProductoSede2}"]`)).toHaveCount(0);

    await page.goto("/admin/sede/pedidos");
    await expect(page.getByRole("heading", { name: "Pedidos de la sede" })).toBeVisible();
    await expect(page.locator(`[data-codigo="${pedidoSede2.codigo}"]`)).toHaveCount(0);
  });

  test("7. HU-02 CA1: ADMIN_SEDE aterriza en el panel, abre /cocina desde «Cocina» y vuelve con «Panel de sede»", async ({
    page,
  }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await expect(page).toHaveURL("/admin/sede/pedidos");
    await expect(page.getByRole("heading", { name: "Pedidos de la sede" })).toBeVisible();

    await page.getByRole("button", { name: "Cocina" }).click();
    await expect(page).toHaveURL("/cocina");
    await expect(page.getByRole("button", { name: "Panel de sede" })).toBeVisible();

    await page.getByRole("button", { name: "Panel de sede" }).click();
    await expect(page).toHaveURL(/\/admin\/sede/);
  });
});
