// =============================================================================
// e2e/paso22-reservas-invitado-registrado.spec.js
// Reservas de invitado y de cliente registrado (HU-36, HU-37; RN-12; RF-NOT-04).
// Backend y frontend reales. Cada prueba usa su propia fecha lejana para no chocar
// con otras reservas y cancela la suya al terminar.
// =============================================================================
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { elegirPrimeraSede, login, registrarClienteApi } from "./helpers";

let contador = 0;
function fechaLejana() {
  contador += 1;
  const dias = 40 + ((Date.now() / 1000) % 50 | 0) + contador;
  return new Date(Date.now() + dias * 24 * 60 * 60 * 1000).toLocaleDateString("sv-SE", { timeZone: "America/Lima" });
}

async function llenarReserva(page, { fecha, hora = "19:00", nombre, telefono }) {
  if (nombre) await page.getByLabel("Nombre completo").fill(nombre);
  if (telefono) await page.getByLabel("Teléfono de contacto").fill(telefono);
  await page.getByLabel("Fecha").fill(fecha);
  await page.locator('[data-hora-slot="' + hora + '"]').click();
  // 4 personas: el tipo «Familiar» (mesa de 4) se preselecciona solo.
  await page.getByLabel("Número de personas").fill("4");
}

async function irAReservar(page) {
  await elegirPrimeraSede(page);
  await page.goto("/reservas");
  await expect(page.getByText(/Reservando en:/)).toBeVisible();
}

async function sinViolacionesGraves(page) {
  const resultados = await new AxeBuilder({ page }).analyze();
  const graves = resultados.violations
    .filter((v) => ["serious", "critical"].includes(v.impact))
    .map((v) => ({ id: v.id, objetivos: v.nodes.map((n) => n.target.join(" ")) }));
  expect(graves).toEqual([]);
}

async function sinDesborde(page) {
  const { ancho, viewport } = await page.evaluate(() => ({
    ancho: document.documentElement.scrollWidth,
    viewport: window.innerWidth,
  }));
  expect(ancho).toBeLessThanOrEqual(viewport);
}

test.describe("Reserva de un invitado", () => {
  test("reserva, conserva el acceso en su navegador, consulta y cancela", async ({ page, browser }) => {
    await irAReservar(page);
    await llenarReserva(page, { fecha: fechaLejana(), nombre: "Invitado Reserva E2E", telefono: "987654321" });
    await page.getByRole("button", { name: "Confirmar reserva" }).click();
    await expect(page.getByRole("heading", { name: "¡Reserva confirmada!" })).toBeVisible();
    await expect(page.getByText("Podrás consultar o cancelar tu reserva desde este mismo navegador.")).toBeVisible();
    const codigoVisible = page.locator("[data-codigo-reserva]");
    await expect(codigoVisible).toHaveText(/^RES-[A-Z0-9]{4}$/);
    const codigo = (await codigoVisible.innerText()).trim();
    expect(codigo).toMatch(/^RES-[A-HJKMNP-Z2-9]{4}$/);
    // Resumen completo, sin datos rotos: personas (de lo enviado en el formulario) y tipo de mesa.
    const resumen = page.locator("[data-resumen-reserva]");
    await expect(resumen).toContainText("4 personas");
    await expect(resumen).toContainText("Tipo de mesa");
    await expect(resumen).toContainText("Familiar");
    await expect(page.locator("main")).not.toContainText(/undefined|null|NaN/);

    await page.getByRole("link", { name: "Consultar o cancelar mi reserva" }).click();
    await expect(page).toHaveURL(new RegExp(`/reservas/codigo/${codigo}$`));
    await expect(page.locator("[data-estado-reserva]")).toHaveText("Pendiente");
    await expect(page.locator("[data-resumen-reserva]")).toContainText("4 personas");
    await expect(page.locator("[data-resumen-reserva]")).toContainText("Familiar");
    await expect(page.locator("main")).not.toContainText(/undefined|null|NaN/);

    // Recargar conserva el acceso (el token quedó en este navegador).
    await page.reload();
    await expect(page.locator("[data-estado-reserva]")).toHaveText("Pendiente");

    // Otro navegador (sin el token) no ve la reserva: mensaje claro, sin revelar datos.
    const otro = await browser.newContext();
    const paginaAjena = await otro.newPage();
    await paginaAjena.goto(`/reservas/codigo/${codigo}`);
    await expect(paginaAjena.getByText(/No encontramos esta reserva en este dispositivo/)).toBeVisible();
    await expect(paginaAjena.getByText("Invitado Reserva E2E")).toHaveCount(0);
    await otro.close();

    // Cancelar pide confirmación y actualiza el estado.
    await page.getByRole("button", { name: "Cancelar reserva" }).click();
    await expect(page.getByText(/¿Seguro que quieres cancelar esta reserva\?/)).toBeVisible();
    await page.getByRole("button", { name: "No, conservarla" }).click();
    await expect(page.locator("[data-estado-reserva]")).toHaveText("Pendiente");
    await page.getByRole("button", { name: "Cancelar reserva" }).click();
    await page.getByRole("button", { name: "Sí, cancelar mi reserva" }).click();
    await expect(page.locator("[data-estado-reserva]")).toHaveText("Cancelada");
    await expect(page.getByRole("status").getByText("Tu reserva fue cancelada.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Cancelar reserva" })).toHaveCount(0);
  });

  test("avisa si falta anticipación o si la sede está cerrada a esa hora", async ({ page }) => {
    await irAReservar(page);

    const [, horaActual] = new Date().toLocaleString("sv-SE", { timeZone: "America/Lima" }).split(" ");
    test.skip(horaActual >= "23:40:00", "Demasiado cerca de la medianoche para armar una hora de hoy");
    const hoy = new Date().toLocaleDateString("sv-SE", { timeZone: "America/Lima" });
    // Hoy solo se ofrecen franjas con al menos 60 minutos de anticipación (HU-36 CA4).
    await page.getByLabel("Fecha").fill(hoy);
    const [h, m] = horaActual.split(":").map(Number);
    const limite = h * 60 + m + 60;
    const franjasHoy = await page.locator("[data-hora-slot]").evaluateAll((els) => els.map((el) => el.dataset.horaSlot));
    for (const franja of franjasHoy) {
      const [fh, fm] = franja.split(":").map(Number);
      expect(fh * 60 + fm).toBeGreaterThanOrEqual(limite);
    }

    // Otro día: solo franjas dentro del horario de la sede (11:00 a. m. a 10:00 p. m.), de 30 en 30 minutos y en 12 horas.
    await page.getByLabel("Fecha").fill(fechaLejana());
    await expect(page.getByText(/Horario de atención: 11:00 a\. m\. – 10:00 p\. m\./)).toBeVisible();
    await expect(page.locator('[data-hora-slot="03:00"]')).toHaveCount(0);
    await expect(page.locator('[data-hora-slot="10:30"]')).toHaveCount(0);
    await expect(page.locator('[data-hora-slot="11:00"]')).toHaveText("11:00 a. m.");
    await expect(page.locator('[data-hora-slot="19:30"]')).toHaveText("7:30 p. m.");
    await expect(page.locator('[data-hora-slot="22:00"]')).toHaveText("10:00 p. m.");
    await expect(page.locator('[data-hora-slot="22:30"]')).toHaveCount(0);
  });
});

test.describe("Reserva de un cliente registrado", () => {
  test("reserva con los datos de su cuenta, la ve en Mi cuenta y otro cliente no accede", async ({ page, request, browser }) => {
    const cliente = await registrarClienteApi(request, "reserva");
    await login(page, cliente);
    await page.waitForURL("/");
    await irAReservar(page);
    await expect(page.getByText("Usaremos el nombre y el teléfono de tu cuenta.", { exact: false })).toBeVisible();

    // Sin escribir nombre ni teléfono: el servidor usa los de su perfil.
    await llenarReserva(page, { fecha: fechaLejana() });
    await page.getByRole("button", { name: "Confirmar reserva" }).click();
    await expect(page.getByRole("heading", { name: "¡Reserva confirmada!" })).toBeVisible();
    await expect(page.getByText("También la verás en Mi cuenta.")).toBeVisible();
    const codigoVisible = page.locator("[data-codigo-reserva]");
    await expect(codigoVisible).toHaveText(/^RES-[A-Z0-9]{4}$/);
    const codigo = (await codigoVisible.innerText()).trim();

    await page.goto("/mi-cuenta");
    const seccion = page.locator("[data-mis-reservas]");
    await expect(seccion.getByRole("heading", { name: "Mis reservas" })).toBeVisible();
    await expect(seccion.getByText(codigo)).toBeVisible();
    await seccion.getByRole("link", { name: "Ver o cancelar" }).first().click();
    await expect(page.locator("[data-estado-reserva]")).toHaveText("Pendiente");
    const resumenDetalle = page.locator("[data-resumen-reserva]");
    await expect(resumenDetalle).toContainText("A nombre de");
    await expect(resumenDetalle).toContainText("Cliente E2E");
    await expect(resumenDetalle).toContainText("Personas");

    // Otro cliente registrado, con sesión, tampoco la ve.
    const otroCliente = await registrarClienteApi(request, "ajeno");
    const contexto = await browser.newContext();
    const paginaAjena = await contexto.newPage();
    await login(paginaAjena, otroCliente);
    await paginaAjena.waitForURL("/");
    await paginaAjena.goto(`/reservas/codigo/${codigo}`);
    await expect(paginaAjena.getByText(/No encontramos esta reserva en este dispositivo/)).toBeVisible();
    await contexto.close();

    // El dueño la cancela y la lista lo refleja.
    await page.getByRole("button", { name: "Cancelar reserva" }).click();
    await page.getByRole("button", { name: "Sí, cancelar mi reserva" }).click();
    await expect(page.locator("[data-estado-reserva]")).toHaveText("Cancelada");
    await page.goto("/mi-cuenta");
    await expect(page.locator("[data-mis-reservas]").getByText("Cancelada")).toBeVisible();
  });

  test("la cuenta sin reservas muestra el estado vacío en español", async ({ page, request }) => {
    const cliente = await registrarClienteApi(request, "sinreservas");
    await login(page, cliente);
    await page.waitForURL("/");
    await page.goto("/mi-cuenta");
    await expect(page.getByText("Aún no tienes reservas")).toBeVisible();
  });
});

test.describe("Móvil 360 px y accesibilidad", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("el formulario, la confirmación y el detalle caben en 360 px y no tienen violaciones graves", async ({ page }) => {
    await irAReservar(page);
    await sinDesborde(page);
    await sinViolacionesGraves(page);
    await llenarReserva(page, { fecha: fechaLejana(), nombre: "Invitado Movil E2E", telefono: "987654321" });
    await page.getByRole("button", { name: "Confirmar reserva" }).click();
    await expect(page.getByRole("heading", { name: "¡Reserva confirmada!" })).toBeVisible();
    await sinDesborde(page);
    await sinViolacionesGraves(page);

    await page.getByRole("link", { name: "Consultar o cancelar mi reserva" }).click();
    await expect(page.locator("[data-estado-reserva]")).toHaveText("Pendiente");
    await sinDesborde(page);
    await sinViolacionesGraves(page);
    const cancelar = page.getByRole("button", { name: "Cancelar reserva" });
    expect((await cancelar.boundingBox()).height).toBeGreaterThanOrEqual(44);
    await cancelar.click();
    await sinDesborde(page);
    await page.getByRole("button", { name: "Sí, cancelar mi reserva" }).click();
    await expect(page.locator("[data-estado-reserva]")).toHaveText("Cancelada");
  });

  test("Mi cuenta con su sección de reservas cabe en 360 px y es accesible", async ({ page, request }) => {
    const cliente = await registrarClienteApi(request, "movil");
    await login(page, cliente);
    await page.waitForURL("/");
    await page.goto("/mi-cuenta");
    await expect(page.getByText("Aún no tienes reservas")).toBeVisible();
    await sinDesborde(page);
    await sinViolacionesGraves(page);
  });
});
