// =============================================================================
// e2e/paso21-fidelizacion.spec.js
// Fidelización (HU-41, HU-42, HU-43): puntos y nivel, canje, cupón en el
// carrito, aviso de nivel y configuración del Súper Administrador.
// Backend y frontend reales; los clientes y su historial se crean por API.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import {
  BACKEND_URL,
  agregarProductoDisponible,
  cabeceraSuperAdmin,
  elegirPrimeraSede,
  emailUnico,
  entregarPedidoDeCliente,
  login,
  registrarClienteApi,
} from "./helpers";

const NIVELES_ORIGINALES = {
  puntos_por_sol: 1, nivel_plata_min: 500, nivel_oro_min: 1500, multiplicador_plata: 1.25, multiplicador_oro: 1.5,
};

async function crearCuponDeCatalogo(request, nombre, datos = {}) {
  const cabecera = await cabeceraSuperAdmin(request);
  const respuesta = await request.post(`${BACKEND_URL}/admin/fidelizacion/catalogo`, {
    headers: cabecera,
    data: { nombre, puntos_requeridos: 10, tipo_descuento: "MONTO", valor: 5, vigencia_dias: 30, ...datos },
  });
  expect(respuesta.status()).toBe(201);
  return (await respuesta.json()).id;
}

async function apagarCupon(request, id) {
  await request.patch(`${BACKEND_URL}/admin/fidelizacion/catalogo/${id}/estado`, {
    headers: await cabeceraSuperAdmin(request),
    data: { activo: false },
  });
}

test.describe("Fidelización del cliente", () => {
  test("el cliente ve su saldo, nivel e historial y canjea un cupón", async ({ page, request }) => {
    const nombre = `Cupón E2E ${Date.now()}`;
    const catalogoId = await crearCuponDeCatalogo(request, nombre);
    try {
      const cliente = await registrarClienteApi(request, "puntos");
      await entregarPedidoDeCliente(request, cliente.token, { cantidad: 2 });

      await login(page, cliente);
      await page.waitForURL("/");
      await page.goto("/mi-cuenta");
      const seccion = page.locator('[data-seccion="puntos"]');
      await expect(seccion.getByRole("heading", { name: "Mis puntos" })).toBeVisible();
      const saldoInicial = parseInt((await seccion.locator("[data-saldo-puntos]").innerText()).split(" ")[0], 10);
      expect(saldoInicial).toBeGreaterThan(10);
      await expect(seccion.locator("[data-nivel]")).toContainText("Bronce");
      await expect(seccion.getByRole("progressbar")).toBeVisible();
      await expect(seccion.getByText("Ganados")).toBeVisible();

      const tarjeta = seccion.locator(`[data-catalogo-item="${nombre}"]`);
      await tarjeta.getByRole("button", { name: "Canjear" }).click();
      await expect(seccion.getByText(/Canjeaste/)).toBeVisible();
      await expect(seccion.locator("[data-saldo-puntos]")).toContainText(String(saldoInicial - 10));
      await expect(seccion.locator("[data-cupon]")).toHaveCount(1);
      await expect(seccion.locator("[data-cupon]")).toContainText("Disponible");
      await expect(seccion.getByText("Canjeados")).toBeVisible();
    } finally {
      await apagarCupon(request, catalogoId);
    }
  });

  test("un cliente con un cupón lo aplica en el carrito y el descuento llega al pedido", async ({ page, request }) => {
    const nombre = `Cupón carrito ${Date.now()}`;
    const catalogoId = await crearCuponDeCatalogo(request, nombre);
    try {
      const cliente = await registrarClienteApi(request, "cupon");
      await entregarPedidoDeCliente(request, cliente.token, { cantidad: 2 });
      const canje = await request.post(`${BACKEND_URL}/fidelizacion/canjes`, {
        headers: { Authorization: `Bearer ${cliente.token}` },
        data: { catalogo_id: catalogoId },
      });
      const codigo = (await canje.json()).cupon.codigo;

      await login(page, cliente);
      await page.waitForURL("/");
      await elegirPrimeraSede(page);
      await page.waitForURL("/");
      await agregarProductoDisponible(page);
      await page.goto("/carrito");
      const bloque = page.locator('[data-seccion="cupon-checkout"]');
      await expect(bloque.getByRole("heading", { name: "Cupón de descuento" })).toBeVisible();

      await bloque.getByRole("button", { name: new RegExp(codigo) }).click();
      await expect(bloque.getByText(/aplicado/)).toBeVisible();
      await expect(page.locator("[data-descuento-cupon]")).toContainText("5.00");

      await page.getByRole("button", { name: "Continuar al pago" }).click();
      await page.waitForURL(/\/pedido\/confirmacion/);

      const lista = await (await request.get(`${BACKEND_URL}/pedidos/mis-pedidos`, {
        headers: { Authorization: `Bearer ${cliente.token}` },
      })).json();
      const ultimo = lista.pedidos[0];
      const detalle = await (await request.get(`${BACKEND_URL}/pedidos/estado/${ultimo.codigo}`, {
        headers: { Authorization: `Bearer ${cliente.token}` },
      })).json();
      expect(detalle.descuento).toBe(5);

      const cupones = await (await request.get(`${BACKEND_URL}/fidelizacion/cupones?estado=USADO`, {
        headers: { Authorization: `Bearer ${cliente.token}` },
      })).json();
      expect(cupones.map((c) => c.codigo)).toContain(codigo);
    } finally {
      await apagarCupon(request, catalogoId);
    }
  });

  test("un código inválido muestra el motivo en español y no aplica descuento", async ({ page, request }) => {
    const cliente = await registrarClienteApi(request, "invalido");
    await login(page, cliente);
    await page.waitForURL("/");
    await elegirPrimeraSede(page);
    await page.waitForURL("/");
    await agregarProductoDisponible(page);
    await page.goto("/carrito");
    await page.getByLabel("Código del cupón").fill("NOEXISTE99");
    await page.getByRole("button", { name: "Aplicar" }).click();
    await expect(page.getByRole("alert").filter({ hasText: "Cupón no encontrado" })).toBeVisible();
    await expect(page.locator("[data-descuento-cupon]")).toHaveCount(0);
  });

  test("el invitado no ve el campo de cupón", async ({ page }) => {
    await elegirPrimeraSede(page);
    await page.waitForURL("/");
    await agregarProductoDisponible(page);
    await page.goto("/carrito");
    await expect(page.getByRole("heading", { name: "Resumen del pedido" })).toBeVisible();
    await expect(page.locator('[data-seccion="cupon-checkout"]')).toHaveCount(0);
  });

  test("al subir de nivel el cliente recibe un aviso accesible en tiempo real", async ({ page, request }) => {
    const cabecera = await cabeceraSuperAdmin(request);
    await request.put(`${BACKEND_URL}/admin/fidelizacion/niveles`, {
      headers: cabecera, data: { nivel_plata_min: 30, nivel_oro_min: 5000 },
    });
    try {
      const cliente = await registrarClienteApi(request, "nivel");
      await login(page, cliente);
      await page.waitForURL("/");
      await page.goto("/mi-cuenta");
      await expect(page.locator('[data-seccion="puntos"] [data-nivel]')).toContainText("Bronce");

      await entregarPedidoDeCliente(request, cliente.token, { cantidad: 2 });

      const aviso = page.locator("[data-aviso-nivel]");
      await expect(aviso.getByRole("status")).toContainText("Subiste a nivel Plata");
      await expect(page.locator('[data-seccion="puntos"] [data-nivel]')).toContainText("Plata");
      await aviso.getByRole("button", { name: "Cerrar aviso de nivel" }).click();
      await expect(aviso).toHaveCount(0);
    } finally {
      await request.put(`${BACKEND_URL}/admin/fidelizacion/niveles`, { headers: cabecera, data: NIVELES_ORIGINALES });
    }
  });

  test("si falla la carga muestra el error en español y permite reintentar; sin datos muestra los vacíos", async ({ page, request }) => {
    const cliente = await registrarClienteApi(request, "vacio");
    let fallar = true;
    await page.route("**/api/fidelizacion/mi-cuenta", (ruta) =>
      fallar
        ? ruta.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ error: "Error interno del servidor." }) })
        : ruta.continue()
    );
    await login(page, cliente);
    await page.waitForURL("/");
    await page.goto("/mi-cuenta");
    const seccion = page.locator('[data-seccion="puntos"]');
    await expect(seccion.getByRole("alert")).toContainText("Error interno");
    fallar = false;
    await seccion.getByRole("button", { name: "Reintentar" }).click();
    await expect(seccion.locator("[data-saldo-puntos]")).toContainText("0");
    await expect(seccion.getByText("Aún no tienes cupones")).toBeVisible();
    await expect(seccion.getByText(/Todavía no tienes movimientos/)).toBeVisible();
  });
});

test.describe("Programa de fidelización del Súper Administrador", () => {
  test("crea, edita y desactiva un cupón del catálogo", async ({ page }) => {
    const nombre = `Cupón admin ${Date.now()}`;
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Fidelización" }).click();
    await expect(page.getByRole("heading", { name: "Programa de fidelización" })).toBeVisible();

    await page.getByRole("button", { name: "Nuevo cupón" }).click();
    const dialogo = page.getByRole("dialog", { name: "Nuevo cupón" });
    await dialogo.getByLabel("Nombre").fill(nombre);
    await dialogo.getByLabel("Puntos requeridos").fill("40");
    await dialogo.getByLabel("Tipo de descuento").selectOption("PORCENTAJE");
    await dialogo.getByLabel("Valor del descuento").fill("150");
    await dialogo.getByRole("button", { name: "Crear cupón" }).click();
    await expect(dialogo.getByRole("alert")).toContainText("100");  // un porcentaje no pasa de 100
    await dialogo.getByLabel("Valor del descuento").fill("15");
    await dialogo.getByRole("button", { name: "Crear cupón" }).click();

    const fila = page.locator(`[data-catalogo-admin="${nombre}"]`);
    await expect(fila).toContainText("15% de descuento");
    await expect(fila).toContainText("Activo");

    await fila.getByRole("button", { name: "Editar" }).click();
    const edicion = page.getByRole("dialog", { name: "Editar cupón" });
    await edicion.getByLabel("Puntos requeridos").fill("55");
    await edicion.getByRole("button", { name: "Guardar cambios" }).click();
    await expect(fila).toContainText("55 puntos");

    await fila.getByRole("button", { name: "Desactivar" }).click();
    // Los cupones inactivos se ocultan por defecto: desaparece de la lista y aparece como inactivo con «Ver inactivos».
    await expect(fila).toHaveCount(0);
    await page.getByRole("button", { name: /Ver inactivos/ }).click();
    await expect(fila).toContainText("Inactivo");
  });

  test("edita los niveles, rechaza combinaciones incoherentes y vuelve a los valores de fábrica", async ({ page, request }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Fidelización" }).click();
    const plata = page.locator('input[name="nivel_plata_min"]');
    const oro = page.locator('input[name="nivel_oro_min"]');
    try {
      await oro.fill("100");
      await page.getByRole("button", { name: "Guardar niveles" }).click();
      await expect(page.getByRole("alert").filter({ hasText: "Oro debe ser mayor" })).toBeVisible();

      await plata.fill("400");
      await oro.fill("1200");
      await page.getByRole("button", { name: "Guardar niveles" }).click();
      await expect(page.getByText(/Niveles actualizados/)).toBeVisible();
    } finally {
      await request.put(`${BACKEND_URL}/admin/fidelizacion/niveles`, {
        headers: await cabeceraSuperAdmin(request), data: NIVELES_ORIGINALES,
      });
    }
  });

  test("las demás cuentas no entran a la pestaña de fidelización", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/super-admin/fidelizacion");
    await expect(page).not.toHaveURL(/super-admin/);
  });
});

test("el correo de un cliente nuevo arranca en Bronce con cero puntos", async ({ request }) => {
  const cliente = await registrarClienteApi(request, emailUnico("nuevo").split("@")[0]);
  const cuenta = await (await request.get(`${BACKEND_URL}/fidelizacion/mi-cuenta`, {
    headers: { Authorization: `Bearer ${cliente.token}` },
  })).json();
  expect(cuenta).toMatchObject({ saldo_puntos: 0, nivel: "BRONCE", puntos_faltantes: 500 });
});
