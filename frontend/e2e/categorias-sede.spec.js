// =============================================================================
// e2e/categorias-sede.spec.js
// Categorías configurables por sede: panel «Categorías» del administrador de sede, aislamiento entre sedes y
// efecto en la carta del cliente. Backend y frontend reales; cada prueba limpia lo que crea.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { BACKEND_URL, login, loginPorApi } from "./helpers";

const SEDE_1 = CUENTAS_SEMILLA.ADMIN_SEDE_1.sedeId;

async function cabecera(request, cuenta) {
  return { Authorization: `Bearer ${await loginPorApi(request, cuenta)}` };
}

async function nombresDeCarta(request, sedeId) {
  const carta = await (await request.get(`${BACKEND_URL}/categorias?sede_id=${sedeId}`)).json();
  return carta.map((c) => c.nombre);
}

test.describe("Categorías por sede", () => {
  test("el admin crea, renombra, oculta, ordena y elimina una categoría desde el panel", async ({ page, request }) => {
    const marca = Date.now();
    const nombre = `Cocteles E2E ${marca}`;
    const renombrada = `Tragos E2E ${marca}`;
    const headers = await cabecera(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/categorias");
    await expect(page.getByRole("heading", { name: "Categorías de la carta" })).toBeVisible();
    try {
      await page.getByLabel("Nueva categoría").fill(nombre);
      await page.getByRole("button", { name: "Crear categoría" }).click();
      await expect(page.locator(`[data-categoria="${nombre}"]`)).toBeVisible();
      await expect(page.getByRole("status").filter({ hasText: "creada" })).toBeVisible();

      await page.getByRole("button", { name: `Renombrar ${nombre}` }).click();
      await page.getByLabel(`Nuevo nombre de ${nombre}`).fill(renombrada);
      await page.getByRole("button", { name: "Guardar" }).click();
      await expect(page.locator(`[data-categoria="${renombrada}"]`)).toBeVisible();

      // Subir la lleva por delante de la anterior; la última categoría no se puede bajar.
      await page.getByRole("button", { name: `Subir ${renombrada}` }).click();
      await expect(page.getByRole("status").filter({ hasText: "Orden actualizado" })).toBeVisible();
      const orden = await (await request.get(`${BACKEND_URL}/admin/categorias`, { headers })).json();
      expect(orden.findIndex((c) => c.nombre === renombrada)).toBe(orden.length - 2);

      // Oculta: desaparece de la carta del cliente; visible: vuelve.
      await page.getByRole("button", { name: `Ocultar ${renombrada}` }).click();
      await expect(page.locator(`[data-categoria="${renombrada}"]`)).toHaveAttribute("data-oculta", "true");
      expect(await nombresDeCarta(request, SEDE_1)).not.toContain(renombrada);
      await page.getByRole("button", { name: `Mostrar ${renombrada}` }).click();
      await expect(page.locator(`[data-categoria="${renombrada}"]`)).toHaveAttribute("data-oculta", "false");
      expect(await nombresDeCarta(request, SEDE_1)).toContain(renombrada);

      await page.getByRole("button", { name: `Eliminar ${renombrada}` }).click();
      await page.getByRole("button", { name: "Eliminar", exact: true }).click();
      await expect(page.locator(`[data-categoria="${renombrada}"]`)).toHaveCount(0);
    } finally {
      for (const c of await (await request.get(`${BACKEND_URL}/admin/categorias`, { headers })).json()) {
        if (c.nombre === nombre || c.nombre === renombrada) await request.delete(`${BACKEND_URL}/admin/categorias/${c.id}`, { headers });
      }
    }
  });

  test("una categoría con platos se elimina moviendo los platos a otra de la misma sede", async ({ request }) => {
    const headers = await cabecera(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    const marca = Date.now();
    const origen = await (await request.post(`${BACKEND_URL}/admin/categorias`, { headers, data: { nombre: `Origen E2E ${marca}` } })).json();
    const destino = await (await request.post(`${BACKEND_URL}/admin/categorias`, { headers, data: { nombre: `Destino E2E ${marca}` } })).json();
    const plato = await (
      await request.post(`${BACKEND_URL}/platillos`, { headers, data: { nombre: `Plato Cat E2E ${marca}`, precio: 9.9, categoria_id: origen.id } })
    ).json();
    try {
      const rechazo = await request.delete(`${BACKEND_URL}/admin/categorias/${origen.id}`, { headers });
      expect(rechazo.status()).toBe(409);
      expect((await rechazo.json()).codigo).toBe("CATEGORIA_CON_PRODUCTOS");
      const ok = await request.delete(`${BACKEND_URL}/admin/categorias/${origen.id}?mover_a=${destino.id}`, { headers });
      expect(ok.status()).toBe(200);
      const platos = await (await request.get(`${BACKEND_URL}/platillos?sede_id=${SEDE_1}&activo=true`)).json();
      expect(platos.find((p) => p.id === plato.id).categoria_id).toBe(destino.id);
    } finally {
      await request.patch(`${BACKEND_URL}/platillos/${plato.id}/estado`, { headers, data: { activo: false } });
      await request.delete(`${BACKEND_URL}/admin/categorias/${destino.id}?mover_a=${(await (await request.get(`${BACKEND_URL}/admin/categorias`, { headers })).json()).find((c) => c.id !== destino.id).id}`, { headers });
    }
  });

  test("un admin de otra sede no puede tocar las categorías de la sede 1 (404 uniforme)", async ({ request }) => {
    const sede1 = await cabecera(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    const sede2 = await cabecera(request, CUENTAS_SEMILLA.ADMIN_SEDE_2);
    const propia = await (await request.post(`${BACKEND_URL}/admin/categorias`, { headers: sede1, data: { nombre: `Privada E2E ${Date.now()}` } })).json();
    try {
      for (const r of [
        await request.put(`${BACKEND_URL}/admin/categorias/${propia.id}`, { headers: sede2, data: { nombre: "Hackeada" } }),
        await request.delete(`${BACKEND_URL}/admin/categorias/${propia.id}`, { headers: sede2 }),
      ]) {
        expect(r.status()).toBe(404);
        expect(await r.json()).toEqual({ error: "Categoría no encontrada.", codigo: "CATEGORIA_NO_ENCONTRADA" });
      }
      const verPropias = await (await request.get(`${BACKEND_URL}/admin/categorias`, { headers: sede2 })).json();
      expect(verPropias.some((c) => c.id === propia.id)).toBe(false);
    } finally {
      await request.delete(`${BACKEND_URL}/admin/categorias/${propia.id}`, { headers: sede1 });
    }
  });
});
