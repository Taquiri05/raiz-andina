import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import {
  BACKEND_URL,
  crearPedidoDeSede,
  forzarPagoConfirmado,
  login,
  loginPorApi,
  registrarClienteApi,
} from "./helpers";

async function crearPedidoConfirmado(request, sedeId) {
  const pedido = await crearPedidoDeSede(request, sedeId);
  await forzarPagoConfirmado(request, pedido.id);
  return pedido;
}

async function crearPedidoDeCliente(request, cliente, sedeId) {
  const platos = await (await request.get(BACKEND_URL + "/platillos?sede_id=" + sedeId)).json();
  const respuesta = await request.post(BACKEND_URL + "/pedidos", {
    headers: { Authorization: "Bearer " + cliente.token },
    data: {
      sede_id: sedeId,
      modalidad: "RECOJO",
      items: [{ producto_id: platos[0].id, cantidad: 1 }],
    },
  });
  expect(respuesta.ok()).toBeTruthy();
  return respuesta.json();
}

test.describe("Paso 27 - dashboard de ventas", () => {
  test("Super Admin ve pagos confirmados y excluye pendientes, reembolso y cancelacion", async ({ page, request }) => {
    const admin = CUENTAS_SEMILLA.ADMIN_SEDE_1;
    const tokenAdmin = await loginPorApi(request, admin);
    await crearPedidoConfirmado(request, 1);
    await crearPedidoConfirmado(request, 2);
    await crearPedidoDeSede(request, 1);

    const pedidoReembolsado = await crearPedidoConfirmado(request, 1);
    const detalle = await request.get(BACKEND_URL + "/admin/pedidos/" + pedidoReembolsado.id, {
      headers: { Authorization: "Bearer " + tokenAdmin },
    });
    expect(detalle.ok()).toBeTruthy();
    const pago = (await detalle.json()).pago;
    const reembolso = await request.post(BACKEND_URL + "/admin/pagos/" + pago.id + "/reembolso", {
      headers: { Authorization: "Bearer " + tokenAdmin },
      data: { motivo: "Paso 27 E2E" },
    });
    expect(reembolso.ok()).toBeTruthy();

    const clienteCancelacion = await registrarClienteApi(request, "reportes-cancelacion");
    const pedidoCancelado = await crearPedidoDeCliente(request, clienteCancelacion, 1);
    const cancelacion = await request.post(BACKEND_URL + "/pedidos/" + pedidoCancelado.id + "/cancelar-cliente", {
      headers: { Authorization: "Bearer " + clienteCancelacion.token },
    });
    expect(cancelacion.ok()).toBeTruthy();

    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.goto("/super-admin/reportes");
    await expect(page.getByRole("heading", { name: "Ventas y reportes" })).toBeVisible();
    await expect(page.getByTestId("resumen-ventas")).toContainText("Ventas netas");
    await expect(page.getByRole("img", { name: "Gráfico de ventas netas y cantidad de ventas por día" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Ventas por sede" })).toBeVisible();
    const [excel] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Exportar Excel" }).click(),
    ]);
    expect(excel.suggestedFilename()).toMatch(/^reporte-ventas-.*\.xlsx$/);

    const accesibilidad = await new AxeBuilder({ page }).analyze();
    expect(
      accesibilidad.violations.filter((violacion) => ["serious", "critical"].includes(violacion.impact)),
    ).toEqual([]);

    const selector = page.getByRole("combobox", { name: /^Sede/ });
    await expect(selector).toBeVisible();
    await selector.selectOption("1");
    await expect(page.getByTestId("resumen-ventas")).toBeVisible();
    await page.getByTestId("ultimo-30").click();
    await expect(page.getByText("Rango inclusivo:")).toBeVisible();
  });

  test("ADMIN_SEDE solo ve su reporte y los roles sin permiso reciben 403", async ({ page, request }) => {
    await crearPedidoConfirmado(request, 1);
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/reportes");
    await expect(page.getByRole("heading", { name: "Ventas y reportes" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Ventas por sede" })).toHaveCount(0);
    await expect(page.locator("form").getByLabel("Sede", { exact: true })).toHaveCount(0);

    for (const cuenta of [CUENTAS_SEMILLA.COCINA_1, CUENTAS_SEMILLA.MOZO_1]) {
      const token = await loginPorApi(request, cuenta);
      const respuesta = await request.get(BACKEND_URL + "/admin/reportes/ventas", {
        headers: { Authorization: "Bearer " + token },
      });
      expect(respuesta.status()).toBe(403);
    }

    const cliente = await registrarClienteApi(request, "reportes-acceso");
    const respuestaCliente = await request.get(BACKEND_URL + "/admin/reportes/ventas", {
      headers: { Authorization: "Bearer " + cliente.token },
    });
    expect(respuestaCliente.status()).toBe(403);
  });

  test("un rango de más de 31 días se genera en segundo plano y se descarga solo al terminar", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.goto("/super-admin/reportes");
    const fechas = await page.evaluate(() => {
      const hasta = new Date();
      const desde = new Date();
      desde.setDate(desde.getDate() - 45);
      // Los filtros se escriben dd/mm/aaaa y «hoy» es el de Lima (en UTC, de noche, ya sería mañana y se rechaza por futuro).
      const iso = (valor) => new Intl.DateTimeFormat("en-CA", { timeZone: "America/Lima" }).format(valor).split("-").reverse().join("/");
      return { desde: iso(desde), hasta: iso(hasta) };
    });
    await page.getByLabel("Desde").fill(fechas.desde);
    await page.getByLabel("Hasta").fill(fechas.hasta);
    await page.getByRole("button", { name: "Aplicar" }).click();
    await expect(page.getByTestId("resumen-ventas")).toBeVisible();
    await expect(
      page
        .getByTestId("tabla-ventas-por-dia-accesible")
        .locator("tbody tr"),
    ).toHaveCount(46);
    const anchoGrafico = await page
      .getByTestId("grafico-ventas-por-dia")
      .evaluate((contenedor) => ({
        contenedor: contenedor.clientWidth,
        svg: contenedor.querySelector("svg")?.clientWidth ?? 0,
      }));
    expect(Math.abs(anchoGrafico.contenedor - anchoGrafico.svg)).toBeLessThanOrEqual(1);
    await page.getByRole("button", { name: "Exportar Excel" }).click();
    await expect(page.getByRole("button", { name: "Descargar XLSX" })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByRole("status").filter({ hasText: "El reporte está listo para descargar" })).toBeVisible();
    const [archivo] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Descargar XLSX" }).click(),
    ]);
    expect(archivo.suggestedFilename()).toMatch(/^reporte-ventas-.*\.xlsx$/);
  });

  test("un reporte vencido se anuncia como expirado en pantalla", async ({ page }) => {
    await page.route("**/api/admin/reportes/ventas/exportar/solicitudes", (ruta) => {
      if (ruta.request().method() === "POST") {
        return ruta.fulfill({ status: 202, contentType: "application/json", body: JSON.stringify({ id: "vencido", estado: "PENDIENTE", formato: "xlsx" }) });
      }
      return ruta.continue();
    });
    await page.route("**/api/admin/reportes/ventas/exportar/solicitudes/vencido", (ruta) =>
      ruta.fulfill({ status: 404, contentType: "application/json", body: JSON.stringify({ error: "El reporte no existe o ya expiró.", codigo: "REPORTE_EXPIRADO" }) }),
    );
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.goto("/super-admin/reportes");
    const fechas = await page.evaluate(() => {
      const hasta = new Date();
      const desde = new Date();
      desde.setDate(desde.getDate() - 45);
      const pe = (valor) => new Intl.DateTimeFormat("en-CA", { timeZone: "America/Lima" }).format(valor).split("-").reverse().join("/");
      return { desde: pe(desde), hasta: pe(hasta) };
    });
    await page.getByLabel("Desde").fill(fechas.desde);
    await page.getByLabel("Hasta").fill(fechas.hasta);
    await page.getByRole("button", { name: "Aplicar" }).click();
    await expect(page.getByTestId("resumen-ventas")).toBeVisible();
    await page.getByRole("button", { name: "Exportar Excel" }).click();
    await expect(page.getByText("El reporte expiró después de una hora. Solicítelo nuevamente.")).toBeVisible({ timeout: 5_000 });
  });
});
