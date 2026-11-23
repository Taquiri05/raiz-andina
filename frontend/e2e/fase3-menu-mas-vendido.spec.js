import { test, expect } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

import { BACKEND_URL, crearPedidoDeSede, elegirPrimeraSede, forzarPagoConfirmado, login, loginPorApi } from "./helpers";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";

const SEDE_ID = 1;
const PRODUCTO = "Puca Picante";
const CARPETA_CAPTURAS = path.resolve("test-results", "capturas-mini-paso-mas-vendido");

async function invalidarCacheConEtiquetas(request, token) {
  const cabeceras = { Authorization: `Bearer ${token}` };
  const productos = await (await request.get(`${BACKEND_URL}/platillos?sede_id=${SEDE_ID}`)).json();
  const producto = productos.find((p) => p.nombre === PRODUCTO);
  const etiquetasManuales = (producto.etiquetas || []).filter((etiqueta) => etiqueta !== "MAS_VENDIDO");
  const respuesta = await request.put(`${BACKEND_URL}/platillos/${producto.id}/etiquetas`, {
    headers: cabeceras,
    data: { etiquetas: etiquetasManuales },
  });
  expect(respuesta.ok()).toBeTruthy();
}

test("cliente ve Más vendido automático y ADMIN_SEDE lo ve calculado sin casilla", async ({ page, request }) => {
  await mkdir(CARPETA_CAPTURAS, { recursive: true });
  // Pago con 50 unidades: domina de forma determinista los datos de los otros specs.
  const pedido = await crearPedidoDeSede(request, SEDE_ID, { nombreProducto: PRODUCTO, cantidad: 50 });
  await forzarPagoConfirmado(request, pedido.id);
  const token = await loginPorApi(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
  // USE_FAKE_REDIS está activo en Playwright; esta operación normal invalida ambos cachés sin dormir.
  await invalidarCacheConEtiquetas(request, token);

  await elegirPrimeraSede(page);
  const tarjeta = page.locator("[data-disponible]", { hasText: PRODUCTO }).first();
  await expect(tarjeta.locator('[data-etiqueta="MAS_VENDIDO"]')).toHaveText("Más vendido");
  await page.screenshot({ path: path.join(CARPETA_CAPTURAS, "01-carta-publica-mas-vendido.png"), fullPage: true });

  await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
  await page.goto("/admin/sede/productos");
  const fila = page.locator(`[data-producto="${PRODUCTO}"]`);
  await expect(fila.locator("[data-etiqueta-calculada]")).toContainText("Calculada automáticamente");
  await page.screenshot({ path: path.join(CARPETA_CAPTURAS, "02-admin-sede-mas-vendido-calculado.png"), fullPage: true });
  await fila.getByRole("button").first().click();
  await expect(page.locator('[data-etiqueta-opcion="MAS_VENDIDO"]')).toHaveCount(0);
  await expect(page.getByText("Más vendido se calcula automáticamente", { exact: false })).toBeVisible();
});
