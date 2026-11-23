// =============================================================================
// e2e/paso15-recuperacion-parametros.spec.js
// Recuperar contraseña (RF-AUT-07, HU-06) y parámetros del sistema
// (RF-ADM-06, HU-52). Corre contra el backend y el frontend reales.
//
// INFRAESTRUCTURA DE TEST, NUNCA DE PRODUCCIÓN: el correo de recuperación no
// sale por ningún proveedor real todavía (backend/app/integrations/mailer.py
// solo lo registra), así que estos tests leen el enlace del "correo enviado"
// con GET /api/dev/correos/ultimo. Ese endpoint solo existe fuera de
// "production" (backend/app/routes/dev_routes.py) — igual que el de pago
// forzado del Paso 12.
// =============================================================================
import { test, expect } from "@playwright/test";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";
import { BACKEND_URL, emailUnico, login, loginPorApi } from "./helpers";

const PASSWORD_INICIAL = "ClaveInicial123";
const PASSWORD_NUEVA = "ClaveNueva12345";

/** Crea un cliente nuevo por API — así no se toca ninguna cuenta semilla. */
async function crearCliente(request) {
  const email = emailUnico("recuperar");
  const respuesta = await request.post(`${BACKEND_URL}/auth/registro`, {
    data: { nombre: "Recuperar E2E", email, password: PASSWORD_INICIAL },
  });
  expect(respuesta.ok()).toBeTruthy();
  return email;
}

/** Enlace de restablecimiento del último correo "enviado" a `email` (endpoint dev-only). */
async function enlaceDeRecuperacion(request, email) {
  const respuesta = await request.get(`${BACKEND_URL}/dev/correos/ultimo`, {
    params: { destinatario: email },
  });
  expect(respuesta.ok()).toBeTruthy();
  const { cuerpo } = await respuesta.json();
  const enlace = cuerpo.match(/https?:\/\/\S+\/restablecer-contrasena\?token=[\w-]+/)?.[0];
  expect(enlace, "el correo trae el enlace de restablecimiento").toBeTruthy();
  // El correo apunta a FRONTEND_URL; el test navega con el baseURL propio.
  return new URL(enlace).pathname + new URL(enlace).search;
}

async function pedirEnlace(page, email) {
  await page.goto("/login");
  await page.getByRole("link", { name: "¿Olvidaste tu contraseña?" }).click();
  await expect(page).toHaveURL("/olvide-contrasena");
  await page.getByPlaceholder("tucorreo@ejemplo.com").fill(email);
  await page.getByRole("button", { name: "Enviar enlace" }).click();
}

async function elegirContrasena(page, password) {
  await page.getByPlaceholder("Mínimo 8 caracteres").fill(password);
  await page.getByPlaceholder("Repite la contraseña").fill(password);
  await page.getByRole("button", { name: "Restablecer contraseña" }).click();
}

test.describe("Paso 15 — Recuperar contraseña", () => {
  test("1. flujo feliz: pedir enlace, restablecer y entrar con la contraseña nueva", async ({
    page,
    request,
  }) => {
    const email = await crearCliente(request);

    await pedirEnlace(page, email);
    await expect(page.getByText(/Si .* está registrado, te enviamos un enlace/)).toBeVisible();

    const enlace = await enlaceDeRecuperacion(request, email);
    await page.goto(enlace);
    await elegirContrasena(page, PASSWORD_NUEVA);

    await expect(page.getByRole("heading", { name: "Contraseña actualizada" })).toBeVisible();
    await page.getByRole("link", { name: "Ir a iniciar sesión" }).click();

    await login(page, { email, password: PASSWORD_NUEVA });
    await expect(page.getByRole("button", { name: "Salir" })).toBeVisible();
  });

  test("2. un enlace ya usado es rechazado con un error claro", async ({ page, request }) => {
    const email = await crearCliente(request);

    await pedirEnlace(page, email);
    await expect(page.getByText(/te enviamos un enlace/)).toBeVisible();
    const enlace = await enlaceDeRecuperacion(request, email);

    await page.goto(enlace);
    await elegirContrasena(page, PASSWORD_NUEVA);
    await expect(page.getByRole("heading", { name: "Contraseña actualizada" })).toBeVisible();

    // Segundo intento con el mismo enlace.
    await page.goto(enlace);
    await elegirContrasena(page, "OtraClave123456");
    await expect(page.getByText("El enlace no es válido o ya venció")).toBeVisible();
    await expect(page.getByRole("link", { name: "Solicitar un enlace nuevo" })).toBeVisible();

    // La contraseña se quedó como la del primer uso.
    const token = await loginPorApi(request, { email, password: PASSWORD_NUEVA });
    expect(token).toBeTruthy();
  });

  test("3. un correo no registrado ve exactamente el mismo mensaje de éxito", async ({ page }) => {
    await pedirEnlace(page, emailUnico("fantasma"));
    await expect(page.getByText(/te enviamos un enlace para restablecer tu contraseña/)).toBeVisible();
    await expect(page.getByRole("heading", { name: "Revisa tu correo" })).toBeVisible();
  });

  test("4. /restablecer-contrasena sin token no deja enviar el formulario", async ({ page }) => {
    await page.goto("/restablecer-contrasena");
    await expect(page.getByText("El enlace está incompleto")).toBeVisible();
    await expect(page.getByRole("button", { name: "Restablecer contraseña" })).toHaveCount(0);
  });

  test("5. las contraseñas que no coinciden se avisan antes de enviar", async ({ page }) => {
    await page.goto("/restablecer-contrasena?token=cualquiera");
    await page.getByPlaceholder("Mínimo 8 caracteres").fill(PASSWORD_NUEVA);
    await page.getByPlaceholder("Repite la contraseña").fill("Distinta12345");
    await page.getByRole("button", { name: "Restablecer contraseña" }).click();
    await expect(page.getByText("Las contraseñas no coinciden")).toBeVisible();
  });
});

test.describe("Paso 15 — Parámetros del sistema", () => {
  const CLAVE = "pedido_alerta_min";

  // Comparten un mismo parámetro real de la BD (y el afterEach lo restaura),
  // así que no pueden correr en paralelo entre sí.
  test.describe.configure({ mode: "serial" });

  // El spec cambia un parámetro real de la BD de desarrollo: se restaura
  // siempre, pase o falle el test.
  test.afterEach(async ({ request }) => {
    const token = await loginPorApi(request, CUENTAS_SEMILLA.SUPER_ADMIN);
    const headers = { Authorization: `Bearer ${token}` };
    const lista = await (await request.get(`${BACKEND_URL}/admin/parametros`, { headers })).json();
    const parametro = lista.find((p) => p.clave === CLAVE && p.sede_id === null);
    await request.put(`${BACKEND_URL}/admin/parametros/${parametro.id}`, {
      headers,
      data: { valor: "15" },
    });
  });

  test("6. SUPER_ADMIN edita un parámetro en el diálogo, confirma «Antes → Después» y la lista lo refleja", async ({ page, request }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Parámetros" }).click();

    await expect(page.getByRole("heading", { name: "Parámetros del sistema" })).toBeVisible();
    const fila = page.locator(`[data-parametro="${CLAVE}"][data-sede-id="global"]`);
    await expect(fila).toBeVisible();
    await expect(fila.locator("[data-valor]")).toHaveText("15 minutos");

    await fila.getByRole("button", { name: /^Editar / }).click();
    const dialogo = page.getByRole("dialog", { name: "Editar parámetro" });
    await expect(dialogo.getByText("Rango permitido: 1 a 120 minutos")).toBeVisible();
    await expect(dialogo.getByText("Valor por defecto: 15 minutos")).toBeVisible();
    await dialogo.locator('input[name="valor"]').fill("21");
    await dialogo.getByRole("button", { name: "Guardar" }).click();
    await expect(dialogo.locator("[data-cambio]")).toContainText("Antes: 15 minutos");
    await expect(dialogo.locator("[data-cambio]")).toContainText("Después: 21 minutos");
    await dialogo.getByRole("button", { name: "Confirmar y aplicar" }).click();

    await expect(dialogo).toHaveCount(0);
    await expect(fila.locator("[data-valor]")).toHaveText("21 minutos");
    await expect(page.locator("[data-mensaje-parametros]")).toContainText("Antes: 15 minutos → Después: 21 minutos");
    await expect(fila.locator("[data-modificado]")).toContainText("Modificado el");

    // Persistió de verdad (no solo en el estado de React): recarga y consulta la API.
    await page.reload();
    await expect(
      page.locator(`[data-parametro="${CLAVE}"][data-sede-id="global"] [data-valor]`)
    ).toHaveText("21 minutos");
    const token = await loginPorApi(request, CUENTAS_SEMILLA.SUPER_ADMIN);
    const lista = await (
      await request.get(`${BACKEND_URL}/admin/parametros`, { headers: { Authorization: `Bearer ${token}` } })
    ).json();
    expect(lista.find((p) => p.clave === CLAVE && p.sede_id === null).valor).toBe("21");
  });

  test("7. cancelar la edición deja el valor como estaba", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Parámetros" }).click();

    const fila = page.locator(`[data-parametro="${CLAVE}"][data-sede-id="global"]`);
    await fila.getByRole("button", { name: /^Editar / }).click();
    const dialogo = page.getByRole("dialog", { name: "Editar parámetro" });
    await dialogo.locator('input[name="valor"]').fill("99");
    await dialogo.getByRole("button", { name: "Cancelar" }).click();

    await expect(dialogo).toHaveCount(0);
    await expect(fila.locator("[data-valor]")).toHaveText("15 minutos");
  });

  test("7b. un valor fuera de rango muestra el rango permitido y no se guarda", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Parámetros" }).click();

    const fila = page.locator(`[data-parametro="${CLAVE}"][data-sede-id="global"]`);
    await fila.getByRole("button", { name: /^Editar / }).click();
    const dialogo = page.getByRole("dialog", { name: "Editar parámetro" });
    await dialogo.locator('input[name="valor"]').fill("500");
    await dialogo.getByRole("button", { name: "Guardar" }).click();
    await expect(dialogo.getByRole("alert")).toContainText("entre 1 y 120 minutos");
    await dialogo.getByRole("button", { name: "Restablecer valor por defecto" }).click();
    await expect(dialogo.locator('input[name="valor"]')).toHaveValue("15");
    await dialogo.getByRole("button", { name: "Cancelar" }).click();
    await expect(fila.locator("[data-valor]")).toHaveText("15 minutos");
  });

  test("7c. Fidelización es de solo lectura y lleva a su pestaña", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Parámetros" }).click();

    await page.getByRole("tab", { name: /^Fidelización/ }).click();
    const seccion = page.locator('[data-seccion="Fidelización"]');
    await expect(seccion).toBeVisible();
    await expect(seccion.locator("h3")).toBeFocused();
    await expect(seccion.getByText("Estos valores se administran en la pestaña Fidelización")).toBeVisible();
    await expect(seccion.getByRole("button", { name: /Editar/ })).toHaveCount(0);
    await seccion.getByRole("link", { name: "Ir a Fidelización" }).click();
    await expect(page).toHaveURL(/\/super-admin\/fidelizacion/);
  });

  test("7d. pestañas por grupo: una sección a la vez, Pedidos por defecto, y el buscador agrupa resultados", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.getByRole("link", { name: "Parámetros" }).click();

    await expect(page.getByRole("tab", { name: /^Pedidos/ })).toHaveAttribute("aria-selected", "true");
    await expect(page.locator('[data-seccion="Pedidos"]')).toBeVisible();
    await expect(page.locator('[data-seccion="Reservas"]')).toHaveCount(0);
    await page.getByRole("tab", { name: /^Reservas/ }).click();
    await expect(page.locator('[data-seccion="Reservas"]')).toBeVisible();
    await expect(page.locator('[data-seccion="Pedidos"]')).toHaveCount(0);
    await page.getByRole("tab", { name: /^Reservas/ }).press("ArrowRight");
    await expect(page.getByRole("tab", { name: /^Lista de espera/ })).toHaveAttribute("aria-selected", "true");

    // Buscar recorre todos los grupos, oculta las pestañas y muestra el contador de resultados.
    await page.getByLabel("Buscar por nombre o descripción").fill("tiempo");
    await expect(page.getByRole("tablist")).toHaveCount(0);
    await expect(page.locator("[data-resultados]")).toContainText("resultado");
    expect(await page.locator("[data-seccion]").count()).toBeGreaterThan(1);
    await page.getByLabel("Buscar por nombre o descripción").fill("zzzzzz");
    await expect(page.locator("[data-vacio-parametros]")).toBeVisible();
    await page.getByRole("button", { name: "Limpiar búsqueda" }).click();
    // Al limpiar vuelve la última pestaña elegida.
    await expect(page.getByRole("tab", { name: /^Lista de espera/ })).toHaveAttribute("aria-selected", "true");
  });

  test("8. un ADMIN_SEDE no ve la pestaña y la API le responde 403", async ({ page, request }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/super-admin/parametros");
    await expect(page).not.toHaveURL(/\/super-admin/);

    const token = await loginPorApi(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    const respuesta = await request.get(`${BACKEND_URL}/admin/parametros`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    expect(respuesta.status()).toBe(403);
  });
});
