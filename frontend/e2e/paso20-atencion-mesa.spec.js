// =============================================================================
// e2e/paso20-atencion-mesa.spec.js
// Atención en mesa (ADR-13, HU-39, HU-53 a HU-57): panel del Mozo, KDS con
// "Mesa N", cobro presencial, aislamiento por sede y alta de Mozo.
// Corre contra el backend y el frontend reales, con las cuentas semilla.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { BACKEND_URL, emailUnico, limpiarSalon, login, loginPorApi } from "./helpers";

const { MOZO_1, MOZO_2, COCINA_1, ADMIN_SEDE_1, SUPER_ADMIN } = CUENTAS_SEMILLA;

test.beforeEach(async ({ request }) => {
  await limpiarSalon(request, MOZO_1, COCINA_1);
});

async function entrarComoMozo(page, cuenta = MOZO_1) {
  await login(page, cuenta);
  await page.waitForURL("/mozo");
  await expect(page.getByRole("heading", { name: "Salón" })).toBeVisible();
  await expect(page.locator("[data-mesa]").first()).toBeVisible();
}

async function abrirPrimeraMesaLibre(page) {
  const mesa = page.locator('[data-mesa][data-estado="LIBRE"]').first();
  const numero = await mesa.getAttribute("data-mesa");
  await mesa.click();
  const dialogo = page.getByRole("dialog", { name: `Mesa ${numero}` });
  await dialogo.getByRole("button", { name: "Abrir cuenta" }).click();
  await expect(dialogo.getByText("Aún no hay pedidos")).toBeVisible();
  return { numero, dialogo };
}

async function agregarPedido(dialogo, platillo = "Puca Picante") {
  await dialogo.getByRole("button", { name: "Agregar pedido" }).click();
  await dialogo.getByRole("button", { name: `Agregar ${platillo}` }).click();
  await dialogo.getByRole("button", { name: "Guardar pedido" }).click();
  await expect(dialogo.locator("[data-pedido-mesa]")).toHaveCount(1);
}

test.describe("Atención en mesa", () => {
  test("el Mozo atiende una mesa de principio a fin y cocina la ve como Mesa N", async ({ page, browser, request }) => {
    await entrarComoMozo(page);
    const { numero, dialogo } = await abrirPrimeraMesaLibre(page);
    await agregarPedido(dialogo);
    const tarjeta = dialogo.locator("[data-pedido-mesa]").first();
    await expect(tarjeta).toContainText("Sin enviar");
    const codigo = await tarjeta.getAttribute("data-pedido-mesa");

    await dialogo.getByRole("button", { name: "Enviar a cocina" }).click();
    await expect(tarjeta).toContainText("Recibido");

    // Cocina (otro contexto) lo ve en el KDS con el número de mesa, sin pago previo.
    const contextoCocina = await browser.newContext();
    const paginaCocina = await contextoCocina.newPage();
    await login(paginaCocina, COCINA_1);
    await paginaCocina.waitForURL("/cocina");
    const tarjetaKds = paginaCocina.locator(`[data-codigo="${codigo}"]`);
    await expect(tarjetaKds).toContainText(`Mesa ${numero}`);
    await tarjetaKds.getByRole("button", { name: "Empezar preparación" }).click();
    await paginaCocina.locator(`[data-codigo="${codigo}"]`).getByRole("button", { name: "Marcar listo" }).click();

    // El pedido de mesa no tiene cliente asociado: el panel administrativo
    // debe identificarlo por mesa y nunca interpolar un id nulo.
    const contextoAdmin = await browser.newContext();
    const paginaAdmin = await contextoAdmin.newPage();
    await login(paginaAdmin, ADMIN_SEDE_1);
    await paginaAdmin.waitForURL("/admin/sede/pedidos");
    await paginaAdmin.goto("/admin/sede/pedidos");
    const filaAdmin = paginaAdmin.locator(`[data-codigo="${codigo}"]`);
    await expect(filaAdmin).toContainText(new RegExp(`(?:Mesa ${numero}|Pedido de mesa)`));
    await expect(filaAdmin).not.toContainText("Cliente #null");
    await contextoAdmin.close();

    // El Mozo recibe el aviso en tiempo real y entrega.
    await page.keyboard.press("Escape");
    await expect(page.locator(`[data-aviso-listo="${codigo}"]`)).toBeVisible();
    await page.locator(`[data-aviso-listo="${codigo}"]`).getByRole("button", { name: "Ver mesa" }).click();
    const dialogo2 = page.getByRole("dialog", { name: `Mesa ${numero}` });
    await dialogo2.getByRole("button", { name: "Marcar entregado" }).click();
    await expect(dialogo2.locator("[data-pedido-mesa]")).toContainText("Entregado");

    // Cierre con cobro presencial: la mesa vuelve a Libre.
    await dialogo2.getByRole("button", { name: "Cerrar cuenta" }).click();
    await dialogo2.getByLabel("Método de pago").selectOption("TARJETA");
    await dialogo2.getByRole("button", { name: "Registrar cobro y cerrar" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.locator(`[data-mesa="${numero}"]`)).toHaveAttribute("data-estado", "LIBRE");
    await contextoCocina.close();

    const token = await loginPorApi(request, MOZO_1);
    const cuentas = await (await request.get(`${BACKEND_URL}/cuentas?estado=CERRADA`, {
      headers: { Authorization: `Bearer ${token}` },
    })).json();
    expect(cuentas.some((c) => c.pedidos.some((p) => p.codigo === codigo))).toBe(true);
  });

  test("cancelar un pedido recalcula la cuenta y no se puede cerrar con pedidos sin entregar", async ({ page }) => {
    await entrarComoMozo(page);
    const { dialogo } = await abrirPrimeraMesaLibre(page);
    await agregarPedido(dialogo);
    await dialogo.getByRole("button", { name: "Cerrar cuenta" }).click();
    // Con pedidos sin entregar el cobro queda deshabilitado y se explica por qué, sin mostrar un error.
    await expect(dialogo.getByRole("button", { name: "Registrar cobro y cerrar" })).toBeDisabled();
    await expect(dialogo.locator("[data-faltan-pedidos]")).toContainText("Faltan pedidos por entregar: 1");
    await expect(dialogo.getByRole("alert")).toHaveCount(0);
    await dialogo.getByRole("button", { name: "Volver" }).click();
    await dialogo.getByRole("button", { name: "Cancelar pedido" }).click();
    await dialogo.getByRole("button", { name: "Sí, cancelar pedido" }).click();
    await expect(dialogo.locator("[data-total-cuenta]")).toContainText("0.00");
  });

  test("otro mozo ve la cuenta como ajena y no puede operarla", async ({ page, browser, request }) => {
    await entrarComoMozo(page);
    const { numero } = await abrirPrimeraMesaLibre(page);

    // Segundo mozo de la misma sede, creado por el Súper Administrador.
    const tokenSuper = await loginPorApi(request, SUPER_ADMIN);
    const email = emailUnico("mozo");
    const alta = await request.post(`${BACKEND_URL}/usuarios`, {
      headers: { Authorization: `Bearer ${tokenSuper}` },
      data: { nombre: "Mozo Dos", email, password: "Mozo12345!", rol: "MOZO", sede_id: MOZO_1.sedeId },
    });
    expect(alta.status()).toBe(201);

    const contexto = await browser.newContext();
    const pagina2 = await contexto.newPage();
    await login(pagina2, { email, password: "Mozo12345!" });
    await pagina2.waitForURL("/mozo");
    const mesa = pagina2.locator(`[data-mesa="${numero}"]`);
    await expect(mesa).toHaveAttribute("data-estado", "OCUPADA");
    await mesa.click();
    const dialogo = pagina2.getByRole("dialog", { name: `Mesa ${numero}` });
    await expect(dialogo).toContainText("otro mozo");
    await expect(dialogo.getByRole("button", { name: "Abrir cuenta" })).toHaveCount(0);
    await expect(dialogo.getByRole("button", { name: "Agregar pedido" })).toHaveCount(0);
    await contexto.close();
  });

  test("el Mozo solo ve las mesas de su sede y no entra a otros paneles", async ({ page, request }) => {
    await entrarComoMozo(page);
    const token = await loginPorApi(request, MOZO_1);
    const propias = await (await request.get(`${BACKEND_URL}/mesas/salon`, {
      headers: { Authorization: `Bearer ${token}` },
    })).json();
    await expect(page.locator("[data-mesa]")).toHaveCount(propias.length);

    // Una mesa de otra sede se responde como inexistente.
    const tokenOtra = await loginPorApi(request, MOZO_2);
    const ajenas = await (await request.get(`${BACKEND_URL}/mesas/salon`, {
      headers: { Authorization: `Bearer ${tokenOtra}` },
    })).json();
    const intento = await request.post(`${BACKEND_URL}/cuentas`, {
      headers: { Authorization: `Bearer ${token}` },
      data: { mesa_id: ajenas[0].id },
    });
    expect(intento.status()).toBe(404);

    for (const ruta of ["/cocina", "/admin/sede/productos", "/super-admin/sedes"]) {
      await page.goto(ruta);
      await expect(page).toHaveURL(/^http:\/\/localhost:5173\/(elegir-sede)?$/);
    }
  });

  test("el Administrador de Sede ve el salón, confirma una reserva y registra su llegada", async ({ page, request }) => {
    const ahoraLima = new Date().toLocaleString("sv-SE", { timeZone: "America/Lima" });
    const [fecha, horaActual] = ahoraLima.split(" ");
    // Desde Clean 6.70/6.71 se reserva con 60 min de anticipación y dentro del horario
    // de la sede (cierra a las 22:00): la última hora de hoy es 22:00 y solo si faltan más de 60 min.
    test.skip(horaActual >= "20:55:00", "Fuera de la ventana para reservar hoy (anticipación de 60 min y cierre a las 22:00)");
    const reserva = await request.post(`${BACKEND_URL}/reservas`, {
      data: {
        sede_id: 1, cliente_nombre: "Cliente Llegada E2E", cliente_contacto: "987654321",
        fecha, hora: "22:00", num_personas: 2, tipo_ocasion: "romantica",
      },
    });
    test.skip(!reserva.ok(), "No hay mesa romántica libre para una reserva de hoy");
    const { codigo_confirmacion: codigo } = await reserva.json();

    await login(page, ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/mesas");
    await expect(page.getByRole("heading", { name: "Mesas de la sede" })).toBeVisible();
    // Las reservas están en la vista «Reservas» (agenda de cualquier día; hoy aparece primero).
    await page.getByRole("tab", { name: "Reservas" }).click();
    const fila = page.locator(`[data-reserva-dia="${codigo}"]`);
    await fila.getByRole("button", { name: "Confirmar" }).click();
    await fila.getByRole("button", { name: "Asistió" }).click();
    await expect(page.getByText("Llegada registrada: la mesa quedó ocupada.")).toBeVisible();
    await expect(fila).toContainText("Asistió");

    // Limpieza: la mesa quedó ocupada por la reserva; se libera a mano desde la vista «Salón».
    await page.getByRole("tab", { name: "Salón" }).click();
    await page.getByRole("button", { name: "Liberar mesa" }).first().click();
    await expect(page.getByText(/Mesa \d+ liberada/)).toBeVisible();
  });

  test("el Súper Administrador da de alta una cuenta de Mozo con sede", async ({ page }) => {
    await login(page, SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Cuentas" }).click();
    const email = emailUnico("mozo");
    await page.getByRole("button", { name: "Nueva cuenta" }).click();
    await page.locator('input[name="nombre"]').fill("Mozo Alta E2E");
    await page.locator('input[name="email"]').fill(email);
    await page.locator('input[name="password"]').fill("Mozo12345!");
    await page.locator('select[name="rol"]').selectOption("MOZO");
    await page.locator('select[name="sede_id"]').selectOption({ label: "Sede 1" });
    await page.getByRole("button", { name: "Crear cuenta" }).click();
    await expect(page.getByText(email)).toBeVisible();
  });
});
