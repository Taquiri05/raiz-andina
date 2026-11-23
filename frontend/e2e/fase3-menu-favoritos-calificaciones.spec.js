// =============================================================================
// e2e/fase3-menu-favoritos-calificaciones.spec.js
// Favoritos (HU-15) y calificaciones (HU-16, RN-14), Paso 26b. Backend y frontend reales.
// D9: NO acumula pedidos. Usa una sede FIJA («E2E Sede Menu (no usar)», se crea una sola vez, se reactiva al empezar y
// queda DESACTIVADA al terminar), dos productos propios y un cliente fijo con UN pedido ENTREGADO que se REUTILIZA;
// el pedido solo se crea (y se lleva hasta ENTREGADO por las rutas existentes) si todavía no existe.
// Los favoritos se quitan al terminar. La calificación no tiene «borrar»: es un upsert del cliente fijo en la sede
// fija, así que cada corrida la fija a un valor propio antes de comprobar.
// =============================================================================
import { test, expect } from "@playwright/test";
import { BACKEND_URL, desactivarSedePorNombre, login } from "./helpers";
import {
  CLIENTE,
  NOMBRE_SEDE,
  PRODUCTO_COMPRADO,
  PRODUCTO_NO_COMPRADO,
  abrirCartaDeLaSedeDePrueba,
  estado,
  limpiarFavoritos,
  prepararEscenario,
} from "./menu-sede-fija";

test.describe("Favoritos y calificaciones (26b)", () => {
  test.beforeEach(async ({ request }) => {
    await prepararEscenario(request);
  });

  test.afterEach(async ({ request }) => {
    try {
      await limpiarFavoritos(request);
    } finally {
      await desactivarSedePorNombre(request, NOMBRE_SEDE);
    }
  });

  test("HU-15: el cliente marca un favorito, persiste al recargar, lo filtra y lo quita; el invitado no puede", async ({ page, browser, request }) => {
    await login(page, CLIENTE);
    await page.waitForURL((url) => !url.pathname.startsWith("/login"));
    await abrirCartaDeLaSedeDePrueba(page);

    const corazon = page.getByRole("button", { name: `Guardar ${PRODUCTO_COMPRADO} en mis favoritos` });
    await corazon.click();
    await expect(page.getByRole("button", { name: `Quitar ${PRODUCTO_COMPRADO} de mis favoritos` })).toHaveAttribute("aria-pressed", "true");

    await page.reload();
    await expect(page.getByRole("button", { name: `Quitar ${PRODUCTO_COMPRADO} de mis favoritos` })).toHaveAttribute("aria-pressed", "true");

    // Filtro «Mis favoritos»: solo queda el plato marcado.
    await page.locator("[data-filtro-favoritos]").click();
    await expect(page.locator("[data-disponible]", { hasText: PRODUCTO_COMPRADO })).toBeVisible();
    await expect(page.locator("[data-disponible]", { hasText: PRODUCTO_NO_COMPRADO })).toHaveCount(0);
    await page.locator("[data-filtro-favoritos]").click();

    // Lo quita y también persiste.
    await page.getByRole("button", { name: `Quitar ${PRODUCTO_COMPRADO} de mis favoritos` }).click();
    await expect(page.getByRole("button", { name: `Guardar ${PRODUCTO_COMPRADO} en mis favoritos` })).toHaveAttribute("aria-pressed", "false");
    await page.reload();
    await expect(page.getByRole("button", { name: `Guardar ${PRODUCTO_COMPRADO} en mis favoritos` })).toHaveAttribute("aria-pressed", "false");

    // El invitado no ve el corazón y la API le responde 401.
    const contexto = await browser.newContext();
    const invitado = await contexto.newPage();
    try {
      await abrirCartaDeLaSedeDePrueba(invitado);
      await expect(invitado.locator("[data-disponible]", { hasText: PRODUCTO_COMPRADO })).toBeVisible();
      await expect(invitado.locator("[data-favorito]")).toHaveCount(0);
    } finally {
      await contexto.close();
    }
    const sinSesion = await request.put(`${BACKEND_URL}/favoritos/${estado.productos[PRODUCTO_COMPRADO]}`);
    expect(sinSesion.status()).toBe(401);
  });

  test("HU-16: el cliente con pedido entregado califica, ve el promedio y actualiza sin duplicar; quien no compró no puede", async ({ page, request }) => {
    await login(page, CLIENTE);
    await page.waitForURL((url) => !url.pathname.startsWith("/login"));
    await abrirCartaDeLaSedeDePrueba(page);

    const tarjetaComprado = page.locator("[data-disponible]", { hasText: PRODUCTO_COMPRADO });
    await tarjetaComprado.getByRole("button", { name: `Calificar ${PRODUCTO_COMPRADO} con 5 estrellas` }).click();
    await expect(tarjetaComprado.locator("[data-promedio]")).toContainText("5.0 (1)");

    // Actualiza: sigue siendo UNA calificación (el total no sube) y el promedio cambia.
    await tarjetaComprado.getByRole("button", { name: `Calificar ${PRODUCTO_COMPRADO} con 3 estrellas` }).click();
    await expect(tarjetaComprado.locator("[data-promedio]")).toContainText("3.0 (1)");
    await expect(tarjetaComprado.getByRole("button", { name: `Calificar ${PRODUCTO_COMPRADO} con 3 estrellas` })).toHaveAttribute("aria-pressed", "true");

    await page.reload();
    await expect(page.locator("[data-disponible]", { hasText: PRODUCTO_COMPRADO }).locator("[data-promedio]")).toContainText("3.0 (1)");

    // El plato que no compró: sin control para calificar y mensaje claro; la API responde 403.
    const tarjetaOtro = page.locator("[data-disponible]", { hasText: PRODUCTO_NO_COMPRADO });
    await expect(tarjetaOtro.locator("[data-calificar]")).toHaveCount(0);
    await expect(tarjetaOtro.locator("[data-no-calificable]")).toContainText("cuando recibas un pedido con este plato");
    const denegado = await request.put(`${BACKEND_URL}/platillos/${estado.productos[PRODUCTO_NO_COMPRADO]}/calificacion`, {
      headers: { Authorization: `Bearer ${estado.tokenCliente}` },
      data: { estrellas: 5 },
    });
    expect(denegado.status()).toBe(403);
    expect((await denegado.json()).codigo).toBe("CALIFICACION_NO_PERMITIDA");
  });
});
