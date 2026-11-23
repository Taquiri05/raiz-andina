import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { BACKEND_URL, login, loginPorApi } from "./helpers";

test("Paso 16 — SUPER_ADMIN consulta una acción del test, filtra y expande su detalle", async ({ page, request }) => {
  await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
  await page.waitForURL("/super-admin/sedes");
  const token = await loginPorApi(request, CUENTAS_SEMILLA.SUPER_ADMIN);
  const headers = { Authorization: `Bearer ${token}` };
  const nombre = `Auditoría E2E ${Date.now()}`;
  const respuesta = await request.post(`${BACKEND_URL}/categorias`, { headers, data: { nombre, sede_id: CUENTAS_SEMILLA.ADMIN_SEDE_1.sedeId } });
  expect(respuesta.status()).toBe(201);
  const categoria = await respuesta.json();
  try {
    await page.getByRole("link", { name: "Auditoría", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Auditoría", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Filtrar", exact: true })).toBeEnabled();
    // Usuario es un combobox: se escribe para filtrar, Personal primero; Escape lo cierra sin elegir nada.
    const usuario = page.getByRole("combobox", { name: "Usuario", exact: true });
    await usuario.fill("superadmin");
    await expect(page.getByRole("listbox", { name: "Usuarios" }).getByRole("option").nth(1)).toContainText("superadmin");
    await usuario.press("Escape");
    await expect(page.getByRole("listbox", { name: "Usuarios" })).toHaveCount(0);
    // La ayuda de «Sede (del recurso)» ya no ocupa el encabezado: vive tras un botón de información.
    await page.getByRole("button", { name: "¿Qué significa la sede del recurso?" }).click();
    await expect(page.getByRole("note")).toContainText("Sede a la que pertenece");
    await page.getByRole("button", { name: "¿Qué significa la sede del recurso?" }).click();
    await page.getByRole("combobox", { name: "Entidad", exact: true }).selectOption("categorias");
    const consulta = page.waitForResponse((r) => r.url().includes("/admin/auditoria?") && r.url().includes("entidad=categorias"));
    await page.getByRole("button", { name: "Filtrar", exact: true }).click();
    expect((await consulta).status()).toBe(200);
    // Lenguaje legible: acción «Creó» y recurso «Categoría: <nombre>», sin códigos ni «#id».
    const fila = page.getByRole("row").filter({ has: page.getByText(`Categoría: ${nombre}`, { exact: true }) });
    await expect(fila).toBeVisible();
    await expect(fila).toContainText("Creó");
    await expect(fila).not.toContainText("CREAR");
    await expect(page.locator("[data-total-eventos]")).toContainText("evento");
    await expect(page.getByRole("list", { name: "Filtros aplicados" })).toContainText("Entidad: Categoría");
    const entidades = page.getByTestId("auditoria-entidad");
    expect(await entidades.count()).toBeGreaterThan(0);
    for (const celda of await entidades.all()) await expect(celda).toContainText("Categoría");
    await fila.getByRole("button", { name: "Ver detalle" }).click();
    const detalle = page.locator('[data-detalle-auditoria="crear"]');
    await expect(detalle).toContainText("Datos con los que se creó");
    await expect(detalle.getByRole("row").filter({ hasText: nombre })).toBeVisible();
    await detalle.getByText("Ver datos completos").click();
    await expect(page.locator("pre").filter({ hasText: nombre }).first()).toBeVisible();
    await fila.getByRole("button", { name: "Ocultar" }).click();
    await expect(page.locator("[data-detalle-auditoria]")).toHaveCount(0);
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByRole("button", { name: "Filtrar", exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  } finally {
    const limpieza = await request.delete(`${BACKEND_URL}/categorias/${categoria.id}`, { headers });
    expect(limpieza.status()).toBe(200);
  }
});
