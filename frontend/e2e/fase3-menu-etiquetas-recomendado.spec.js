// =============================================================================
// e2e/fase3-menu-etiquetas-recomendado.spec.js
// Etiquetas (HU-13) y plato recomendado del día (HU-14), Paso 26a. Backend y frontend reales.
// NO crea pedidos ni sedes (D9): usa productos sembrados de la sede 1 y deja todo como estaba (etiquetas y
// recomendado restaurados en `finally`).
// =============================================================================
import { test, expect } from "@playwright/test";
import { BACKEND_URL, elegirPrimeraSede, login, loginPorApi } from "./helpers";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";

const SEDE = 1;

async function estadoInicial(request, token) {
  const cab = { Authorization: `Bearer ${token}` };
  const platillos = await (await request.get(`${BACKEND_URL}/platillos?sede_id=${SEDE}`)).json();
  const hoy = await (await request.get(`${BACKEND_URL}/recomendado-del-dia?sede_id=${SEDE}`)).json();
  return { cab, platillos, recomendadoPrevio: hoy.platillo?.id ?? null };
}

async function restaurar(request, cab, platillos, recomendadoPrevio, etiquetasPrevias) {
  for (const p of platillos) {
    const previas = etiquetasPrevias[p.id] ?? [];
    if (JSON.stringify(previas) !== JSON.stringify(p.etiquetas ?? [])) {
      await request.put(`${BACKEND_URL}/platillos/${p.id}/etiquetas`, { headers: cab, data: { etiquetas: previas } });
    }
  }
  if (recomendadoPrevio) {
    await request.put(`${BACKEND_URL}/admin/recomendado-del-dia`, { headers: cab, data: { producto_id: recomendadoPrevio } });
  } else {
    await request.delete(`${BACKEND_URL}/admin/recomendado-del-dia`, { headers: cab });
  }
}

test.describe("Etiquetas y plato recomendado (26a)", () => {
  test("el administrador etiqueta un plato y el cliente ve los distintivos con texto", async ({ page, browser, request }) => {
    const token = await loginPorApi(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    const { cab, platillos, recomendadoPrevio } = await estadoInicial(request, token);
    const etiquetasPrevias = Object.fromEntries(platillos.map((p) => [p.id, p.etiquetas ?? []]));
    const nombre = "Puca Picante";
    try {
      await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
      await page.waitForURL((url) => !url.pathname.startsWith("/login"));
      await page.goto("/admin/sede/productos");
      const fila = page.locator(`[data-producto="${nombre}"]`);
      await fila.getByRole("button").first().click(); // Editar
      await page.locator('[data-etiqueta-opcion="PICANTE"]').check();
      await page.locator('[data-etiqueta-opcion="NUEVO"]').check();
      await page.getByRole("button", { name: "Guardar cambios" }).click();
      await expect(fila.getByText("Picante", { exact: true })).toBeVisible();
      await expect(fila.getByText("Nuevo", { exact: true })).toBeVisible();

      // El cliente (otro contexto, sin sesión) ve los distintivos con texto en la tarjeta del producto.
      const contexto = await browser.newContext();
      const paginaCliente = await contexto.newPage();
      try {
        await elegirPrimeraSede(paginaCliente);
        await expect(paginaCliente).toHaveURL("/");
        const tarjeta = paginaCliente.locator("[data-disponible]", { hasText: nombre }).first();
        await expect(tarjeta.locator('[data-etiqueta="PICANTE"]')).toHaveText("Picante");
        await expect(tarjeta.locator('[data-etiqueta="NUEVO"]')).toHaveText("Nuevo");
      } finally {
        await contexto.close();
      }
    } finally {
      await restaurar(request, cab, platillos, recomendadoPrevio, etiquetasPrevias);
    }
  });

  test("el administrador elige el recomendado de hoy, aparece al inicio y el siguiente lo reemplaza", async ({ page, browser, request }) => {
    const token = await loginPorApi(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    const { cab, platillos, recomendadoPrevio } = await estadoInicial(request, token);
    const etiquetasPrevias = Object.fromEntries(platillos.map((p) => [p.id, p.etiquetas ?? []]));
    const primero = "Puca Picante";
    const segundo = platillos.find((p) => p.nombre !== primero && p.activo && p.disponible)?.nombre;
    expect(segundo, "hace falta un segundo producto disponible en la sede 1").toBeTruthy();
    try {
      await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
      await page.waitForURL((url) => !url.pathname.startsWith("/login"));
      await page.goto("/admin/sede/productos");
      await page.getByRole("button", { name: `Destacar ${primero} hoy` }).click();
      await expect(page.locator(`[data-producto="${primero}"] [data-recomendado-hoy]`)).toBeVisible();

      const contexto = await browser.newContext();
      const paginaCliente = await contexto.newPage();
      try {
        await elegirPrimeraSede(paginaCliente);
        const destacado = paginaCliente.locator("[data-recomendado-del-dia]");
        await expect(destacado).toContainText(primero);
        await expect(destacado.getByRole("heading", { name: "Recomendado de hoy" })).toBeVisible();
        // Está al inicio: antes que la primera categoría de la carta.
        const arribaDelDestacado = await destacado.evaluate(
          (el) => el.getBoundingClientRect().top < document.querySelector("section:not([data-recomendado-del-dia]) h2").getBoundingClientRect().top
        );
        expect(arribaDelDestacado).toBe(true);

        // Elegir otro lo REEMPLAZA (uno por día y sede).
        await page.getByRole("button", { name: `Destacar ${segundo} hoy` }).click();
        await expect(page.locator(`[data-producto="${segundo}"] [data-recomendado-hoy]`)).toBeVisible();
        await expect(page.locator("[data-recomendado-hoy]")).toHaveCount(1);
        await paginaCliente.reload();
        const nuevo = paginaCliente.locator("[data-recomendado-del-dia]");
        await expect(nuevo).toContainText(segundo);
        await expect(nuevo).not.toContainText(primero);
      } finally {
        await contexto.close();
      }
    } finally {
      await restaurar(request, cab, platillos, recomendadoPrevio, etiquetasPrevias);
    }
  });
});
