import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import {
  apagarCuponDeCatalogo,
  agregarProductoDisponible,
  crearPedidoPagadoEnvejecido,
  ejecutarAlertaDemora,
  elegirPrimeraSede,
  limpiarSalon,
  login,
  prepararClienteConCupon,
} from "./helpers";

async function esperarSinViolacionesGraves(page) {
  const resultados = await new AxeBuilder({ page }).analyze();
  const graves = resultados.violations
    .filter((violacion) => ["serious", "critical"].includes(violacion.impact))
    .map((violacion) => ({
      id: violacion.id,
      impacto: violacion.impact,
      objetivos: violacion.nodes.map((nodo) => nodo.target.join(" ")),
    }));

  expect(graves).toEqual([]);
}

test.describe("Accesibilidad básica", () => {
  test("las pantallas públicas clave no tienen violaciones serias o críticas", async ({ page }) => {
    const pantallas = [
      ["/elegir-sede", page.getByRole("heading", { name: "Elige tu sede" })],
      ["/login", page.getByRole("heading", { name: "Iniciar sesión" })],
      ["/registro", page.getByRole("heading", { name: "Crear cuenta" })],
    ];

    for (const [ruta, lista] of pantallas) {
      await page.goto(ruta);
      await lista.waitFor();
      await esperarSinViolacionesGraves(page);
    }
  });

  test("los campos de acceso tienen etiquetas asociadas", async ({ page }) => {
    await page.goto("/login");

    await expect(page.getByLabel(/^Correo electrónico(?:\s*\*)?$/)).toHaveAttribute("name", "email");
    const contrasena = page.getByLabel(/^Contraseña(?:\s*\*)?$/);
    await expect(contrasena).toHaveAttribute("name", "password");
    await expect(contrasena).toHaveAttribute("type", "password");

    const id = await contrasena.getAttribute("id");
    expect(id).toBeTruthy();
    const mostrar = page.getByRole("button", { name: "Mostrar contraseña", exact: true });
    await expect(mostrar).toHaveAttribute("aria-controls", id);
    await mostrar.click();
    await expect(contrasena).toHaveAttribute("type", "text");
    await page.getByRole("button", { name: "Ocultar contraseña", exact: true }).click();
    await expect(contrasena).toHaveAttribute("type", "password");
  });

  test("el diálogo se cierra con Escape y devuelve el foco a quien lo abrió", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");

    const activarDialogo = page.getByRole("button", { name: "Nueva sede" });
    await activarDialogo.focus();
    await activarDialogo.click();

    const dialogo = page.getByRole("dialog", { name: "Nueva sede" });
    await expect(dialogo).toBeVisible();
    await expect(dialogo.getByRole("button", { name: "Cerrar diálogo" })).toBeFocused();

    await page.keyboard.press("Escape");
    await expect(dialogo).toBeHidden();
    await expect(activarDialogo).toBeFocused();
  });

  test("las alertas de pedido demorado no tienen violaciones serias o críticas", async ({ page, request }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/alertas");
    await expect(page.getByRole("heading", { name: "Alertas de pedidos demorados" })).toBeVisible();

    const pedido = await crearPedidoPagadoEnvejecido(request, 1);
    await ejecutarAlertaDemora(request);
    await expect(page.locator("[data-alerta-nueva]")).toContainText(pedido.codigo);
    await esperarSinViolacionesGraves(page);
  });

  test("el panel del Mozo y su diálogo de mesa no tienen violaciones serias o críticas", async ({ page, request }) => {
    await limpiarSalon(request, CUENTAS_SEMILLA.MOZO_1, CUENTAS_SEMILLA.COCINA_1);
    await login(page, CUENTAS_SEMILLA.MOZO_1);
    await page.waitForURL("/mozo");
    await expect(page.locator("[data-mesa]").first()).toBeVisible();
    await esperarSinViolacionesGraves(page);

    await page.locator('[data-mesa][data-estado="LIBRE"]').first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await esperarSinViolacionesGraves(page);
  });

  test("Mis puntos, el cupón del carrito y la pantalla del administrador no tienen violaciones serias o críticas", async ({ page, request }) => {
    const { cliente, catalogoId, codigo } = await prepararClienteConCupon(request);
    try {
      await login(page, cliente);
      await page.waitForURL("/");
      await page.goto("/mi-cuenta");
      await expect(page.locator("[data-saldo-puntos]")).toBeVisible();
      await esperarSinViolacionesGraves(page);

      await elegirPrimeraSede(page);
      await page.waitForURL("/");
      await agregarProductoDisponible(page);
      await page.goto("/carrito");
      await page.locator('[data-seccion="cupon-checkout"]').getByRole("button", { name: new RegExp(codigo) }).click();
      await expect(page.locator("[data-descuento-cupon]")).toBeVisible();
      await esperarSinViolacionesGraves(page);
    } finally {
      await apagarCuponDeCatalogo(request, catalogoId);
    }

    await page.evaluate(() => window.localStorage.clear());
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.goto("/super-admin/fidelizacion");
    await expect(page.getByRole("heading", { name: "Programa de fidelización" })).toBeVisible();
    await esperarSinViolacionesGraves(page);
    await page.getByRole("button", { name: "Nuevo cupón" }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await esperarSinViolacionesGraves(page);
  });

  test("el tablero de cocina no tiene violaciones serias o críticas", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.COCINA_1);
    await page.waitForURL("/cocina");
    await page.getByRole("heading", { name: "Recibido" }).waitFor();

    await esperarSinViolacionesGraves(page);
  });
});
