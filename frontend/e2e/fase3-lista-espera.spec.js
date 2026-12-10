// =============================================================================
// e2e/fase3-lista-espera.spec.js
// Lista de espera de reservas (HU-38, RF-RES-05, RF-NOT-04). Backend y frontend reales.
// Usa UNA sede de nombre fijo con UNA mesa propia (se crea una sola vez y se reutiliza). Al terminar
// cancela las reservas y entradas que creó y deja la sede DESACTIVADA, para que corridas repetidas
// no acumulen sedes ni mesas.
// =============================================================================
import { test, expect } from "@playwright/test";
import { BACKEND_URL, cabeceraSuperAdmin } from "./helpers";

const NOMBRE_SEDE = "E2E Sede Lista Espera (no usar)";
const HORA = "13:00";

let cabecera;
let sedeId;
let fecha;
let reservas = []; // { codigo, token }
let entradas = []; // { id, token }

function fechaLejana(escenario, repeticion) {
  const dias = 60 + escenario + repeticion * 3;
  return new Date(Date.now() + dias * 24 * 60 * 60 * 1000).toLocaleDateString("sv-SE", { timeZone: "America/Lima" });
}

const telefono = () => "9" + String(Math.floor(Math.random() * 1e8)).padStart(8, "0");

async function cambiarEstadoSede(request, activa) {
  const r = await request.patch(`${BACKEND_URL}/sedes/${sedeId}/estado`, { headers: cabecera, data: { activa } });
  if (!r.ok()) throw new Error(`No se pudo poner la sede de prueba en activa=${activa}: ${r.status()}`);
}

/** Crea la sede de prueba solo si no existe; si existe, la reactiva. Asegura UNA mesa activa (sin duplicar). */
async function prepararSedeConUnaMesa(request) {
  const sedes = await (await request.get(`${BACKEND_URL}/sedes/admin`, { headers: cabecera })).json();
  let sede = sedes.find((s) => s.nombre === NOMBRE_SEDE);
  if (!sede) {
    const alta = await request.post(`${BACKEND_URL}/sedes`, {
      headers: cabecera,
      data: { nombre: NOMBRE_SEDE, direccion: "Jr. Lista Espera 1, Ayacucho", hora_apertura: "08:00", hora_cierre: "23:00" },
    });
    if (!alta.ok()) throw new Error(`No se pudo crear la sede de prueba: ${alta.status()} ${await alta.text()}`);
    sede = await alta.json();
  }
  sedeId = sede.id;
  await cambiarEstadoSede(request, true);

  const activas = await (await request.get(`${BACKEND_URL}/mesas`, { headers: cabecera })).json();
  if (activas.some((m) => m.sede_id === sedeId)) return;
  const alta = await request.post(`${BACKEND_URL}/mesas`, {
    headers: cabecera,
    data: { sede_id: sedeId, numero: 1, capacidad: 4, tipo_ocasion: "familiar" },
  });
  if (!alta.ok()) {
    throw new Error(`La sede de prueba no tiene mesa activa y no se pudo crear (¿está inactiva la mesa 1?): ${alta.status()}`);
  }
}

async function reservarPorApi(request, nombre = "Invitado Ocupa") {
  const r = await request.post(`${BACKEND_URL}/reservas`, {
    data: {
      sede_id: sedeId, cliente_nombre: nombre, cliente_contacto: telefono(),
      fecha, hora: HORA, num_personas: 2, tipo_ocasion: "familiar",
    },
  });
  if (!r.ok()) throw new Error(`No se pudo reservar la mesa de prueba: ${r.status()} ${await r.text()}`);
  const creada = await r.json();
  const registro = { codigo: creada.codigo_confirmacion, token: creada.token_seguimiento };
  reservas.push(registro);
  return registro;
}

async function cancelarReservaPorApi(request, { codigo, token }) {
  return request.post(`${BACKEND_URL}/reservas/codigo/${encodeURIComponent(codigo)}/cancelar`, {
    headers: { "X-Reserva-Token": token },
  });
}

async function elegirSedeDePrueba(page) {
  await page.goto("/elegir-sede");
  await page.getByRole("heading", { name: NOMBRE_SEDE }).click();
  await expect(page).toHaveURL("/");
}

async function llenarReserva(page, { nombre, contacto }) {
  await page.getByLabel("Nombre completo").fill(nombre);
  await page.getByLabel("Teléfono de contacto").fill(contacto);
  await page.getByLabel("Fecha").fill(fecha);
  await page.locator('[data-hora-slot="' + HORA + '"]').click();
  // 4 personas: el tipo «Familiar» (mesa de 4) se preselecciona solo.
  await page.getByLabel("Número de personas").fill("4");
}

/** Un segundo invitado intenta reservar, no hay mesa y se anota en la lista de espera por la interfaz. */
async function anotarseEnLaLista(page, contacto) {
  await elegirSedeDePrueba(page);
  await page.goto("/reservas");
  await expect(page.getByText(/Reservando en:/)).toBeVisible();
  await llenarReserva(page, { nombre: "Invitado En Espera", contacto });
  await page.getByRole("button", { name: "Confirmar reserva" }).click();
  await expect(page.getByRole("alert")).toContainText(/No hay mesas disponibles/);
  await page.getByRole("button", { name: "Anotarme en lista de espera" }).click();
  await expect(page).toHaveURL(/\/reservas\/lista-espera\/\d+$/);
  const id = Number(page.url().split("/").pop());
  const token = await page.evaluate((i) => localStorage.getItem(`raiz-andina:lista-espera:${i}`), id);
  entradas.push({ id, token });
  return id;
}

test.beforeAll(async ({ request }) => {
  cabecera = await cabeceraSuperAdmin(request);
  await prepararSedeConUnaMesa(request);
});

test.beforeEach(() => {
  reservas = [];
  entradas = [];
});

test.afterEach(async ({ request }) => {
  // Deja la sede de prueba sin reservas ni entradas activas, pase lo que pase en la prueba.
  for (const entrada of entradas) {
    if (entrada.token) {
      await request.post(`${BACKEND_URL}/reservas/lista-espera/${entrada.id}/cancelar`, {
        headers: { "X-Reserva-Token": entrada.token },
      });
    }
  }
  for (const reserva of reservas) await cancelarReservaPorApi(request, reserva);
});

test.afterAll(async ({ request }) => {
  // Red de seguridad: la sede de prueba nunca queda activa.
  if (sedeId) await cambiarEstadoSede(request, false);
});

test.describe("Lista de espera (HU-38)", () => {
  test("se anota, ve su lugar, recibe el aviso sin recargar y puede reservar ahora", async ({ page, request }, testInfo) => {
    fecha = fechaLejana(0, testInfo.repeatEachIndex);
    const primera = await reservarPorApi(request);
    const contacto = telefono();
    await anotarseEnLaLista(page, contacto);
    await expect(page.locator("[data-estado-lista-espera]")).toHaveText("En la lista de espera");
    await expect(page.locator("[data-posicion-lista-espera]")).toContainText("1");

    // Se libera la mesa por la API y la pantalla del segundo invitado avisa SIN recargar.
    const cancelacion = await cancelarReservaPorApi(request, primera);
    expect(cancelacion.ok()).toBeTruthy();
    await expect(page.locator("[data-lista-espera-notificado]")).toContainText("Se liberó una mesa", { timeout: 15_000 });
    await expect(page.locator("[data-estado-lista-espera]")).toHaveText("Se liberó una mesa");

    // "Reservar ahora" lleva al formulario con los datos precargados; la disponibilidad se revalida al confirmar.
    await page.getByRole("button", { name: "Reservar ahora" }).click();
    await expect(page).toHaveURL(/\/reservas\?/);
    await expect(page.getByLabel("Fecha")).toHaveValue(fecha);
    await expect(page.locator('[data-hora-slot="' + HORA + '"]')).toHaveAttribute("aria-checked", "true");
    await page.getByLabel("Nombre completo").fill("Invitado En Espera");
    await page.getByLabel("Teléfono de contacto").fill(contacto);
    const [respuesta] = await Promise.all([
      page.waitForResponse((r) => new URL(r.url()).pathname === "/api/reservas" && r.request().method() === "POST"),
      page.getByRole("button", { name: "Confirmar reserva" }).click(),
    ]);
    await expect(respuesta.ok()).toBeTruthy();
    const creada = await respuesta.json();
    reservas.push({ codigo: creada.codigo_confirmacion, token: creada.token_seguimiento });

    await expect(page.getByRole("heading", { name: "¡Reserva confirmada!" })).toBeVisible();
    await expect(page.locator("[data-codigo-reserva]")).toHaveText(creada.codigo_confirmacion);
    expect(creada.codigo_confirmacion).toMatch(/^RES-[A-Z0-9]{4}$/);

    // La entrada queda CONVERTIDA (se reserva con el mismo teléfono de quien fue avisado).
    await page.goto(`/reservas/lista-espera/${entradas[0].id}`);
    await expect(page.locator("[data-estado-lista-espera]")).toHaveText("Reserva realizada");
  });

  test("puede salir de la lista", async ({ page, request }, testInfo) => {
    fecha = fechaLejana(1, testInfo.repeatEachIndex);
    await reservarPorApi(request);
    const id = await anotarseEnLaLista(page, telefono());
    await page.getByRole("button", { name: "Salir de la lista" }).click();
    await expect(page.locator("[data-estado-lista-espera]")).toHaveText("Saliste de la lista");
    await expect(page.getByRole("button", { name: "Salir de la lista" })).toHaveCount(0);

    // Recargar muestra el mismo estado y sin el token ya no hay acceso (404 uniforme en la API).
    const api = await request.get(`${BACKEND_URL}/reservas/lista-espera/${id}`);
    expect(api.status()).toBe(404);
  });

  test("otro navegador sin el token no ve la entrada", async ({ page, request, browser }, testInfo) => {
    fecha = fechaLejana(2, testInfo.repeatEachIndex);
    await reservarPorApi(request);
    const id = await anotarseEnLaLista(page, telefono());
    const otro = await browser.newContext();
    const ajena = await otro.newPage();
    await ajena.goto(`/reservas/lista-espera/${id}`);
    await expect(ajena.getByText(/No encontramos esta entrada en este dispositivo/)).toBeVisible();
    await otro.close();
  });
});
