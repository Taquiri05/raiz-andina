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

async function verificarRecomendado(pagina, producto, anterior) {
  const catalogo = pagina.getByRole("region", { name: "Nuestra Carta", exact: true });
  const tarjetas = catalogo.locator("[data-disponible]:not([data-recomendado-del-dia] [data-disponible])");
  const primeraTarjeta = tarjetas.first();
  await expect(primeraTarjeta).toBeVisible();
  await expect(primeraTarjeta.getByRole("heading", { name: producto.nombre, exact: true })).toBeVisible();
  await expect(primeraTarjeta.getByText("Recomendado", { exact: true })).toBeVisible();
  await expect(catalogo.getByText("Recomendado", { exact: true })).toHaveCount(1);
  if (anterior) {
    const tarjetaAnterior = tarjetas.filter({ has: pagina.getByRole("heading", { name: anterior.nombre, exact: true }) });
    await expect(tarjetaAnterior).toBeVisible();
    await expect(tarjetaAnterior.getByText("Recomendado", { exact: true })).toHaveCount(0);
  }

  const destacado = pagina.locator("[data-recomendado-del-dia]");
  await expect(destacado).toHaveCount(1);
  if (producto.imagen_url) {
    const portada = pagina.getByRole("region", { name: "Cabecera de la sede y platos destacados", exact: true });
    await portada.getByRole("button", { name: /^Ir a la diapositiva \d+ de \d+: Platos destacados$/ }).click();
  } else {
    await expect(catalogo.getByRole("region", { name: "Recomendado de hoy", exact: true })).toBeVisible();
  }
  await expect(destacado.getByRole("heading", { name: "Recomendado de hoy", exact: true })).toBeVisible();
  await expect(destacado.getByText(producto.nombre, { exact: true })).toBeVisible();
  if (anterior) await expect(destacado.getByText(anterior.nombre, { exact: true })).toHaveCount(0);

  await expect.poll(async () => {
    const [bloque, tarjeta] = await Promise.all([destacado.boundingBox(), primeraTarjeta.boundingBox()]);
    return Boolean(bloque && tarjeta && bloque.y < tarjeta.y);
  }, { message: "el destacado debe aparecer antes de la primera tarjeta del catálogo" }).toBe(true);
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
    const disponibles = platillos.filter((p) => p.activo && p.disponible);
    const primero = disponibles.find((p) => p.nombre === "Puca Picante" && p.id !== recomendadoPrevio)
      ?? disponibles.find((p) => p.id !== recomendadoPrevio);
    const segundo = disponibles.find((p) => p.id !== primero?.id);
    expect(primero, "hace falta un producto disponible que aún no sea el recomendado").toBeTruthy();
    expect(segundo, "hace falta un segundo producto disponible en la sede 1").toBeTruthy();
    try {
      await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
      await page.waitForURL((url) => !url.pathname.startsWith("/login"));
      await page.goto("/admin/sede/productos");
      const marcaDelProducto = (producto) => page.locator("[data-producto]")
        .filter({ has: page.getByRole("heading", { name: producto.nombre, exact: true }) })
        .getByText("Recomendado hoy", { exact: true });
      await page.getByRole("button", { name: `Destacar ${primero.nombre} hoy`, exact: true }).click();
      await expect(page.getByRole("button", { name: `Quitar ${primero.nombre} como destacado de hoy`, exact: true })).toHaveAttribute("aria-pressed", "true");
      await expect(marcaDelProducto(primero)).toBeVisible();

      const contexto = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: "reduce" });
      const paginaCliente = await contexto.newPage();
      try {
        await elegirPrimeraSede(paginaCliente);
        await verificarRecomendado(paginaCliente, primero);

        // Elegir otro lo REEMPLAZA (uno por día y sede).
        await page.getByRole("button", { name: `Destacar ${segundo.nombre} hoy`, exact: true }).click();
        await expect(page.getByRole("button", { name: `Quitar ${segundo.nombre} como destacado de hoy`, exact: true })).toHaveAttribute("aria-pressed", "true");
        await expect(page.getByRole("button", { name: `Destacar ${primero.nombre} hoy`, exact: true })).toHaveAttribute("aria-pressed", "false");
        await expect(marcaDelProducto(segundo)).toBeVisible();
        await expect(marcaDelProducto(primero)).toHaveCount(0);
        await expect(page.locator("[data-recomendado-hoy]")).toHaveCount(1);
        await paginaCliente.reload();
        await verificarRecomendado(paginaCliente, segundo, primero);
      } finally {
        await contexto.close();
      }
    } finally {
      await restaurar(request, cab, platillos, recomendadoPrevio, etiquetasPrevias);
    }
  });
});
