// =============================================================================
// e2e/fase3-paso18-repetir-pedido.spec.js
// Repetir un pedido (HU-23, RF-PED-09). Backend y frontend reales.
// Cada prueba crea sus propios productos (nombre único) y su propio pedido por las rutas
// de administración existentes; todo cambio de precio o de agotado se restaura en un
// finally y, al terminar, los productos propios quedan desactivados.
// =============================================================================
import { test, expect } from "@playwright/test";
import {
  BACKEND_URL,
  agregarProductoDisponible,
  avanzarEstadoPedido,
  cabeceraSuperAdmin,
  elegirPrimeraSede,
  login,
  registrarClienteApi,
} from "./helpers";

let cabecera;
let sedeIds;
let creados = [];
const verificaciones = [];

const sufijo = () => `${Date.now().toString(36)}${Math.floor(Math.random() * 1000)}`;

async function sedeElegida(page) {
  return page.evaluate(() => JSON.parse(localStorage.getItem("sede-storage")).state.sedeId);
}

async function crearProducto(request, sedeId, nombre, precio, imagenUrl) {
  // Las categorías son por sede: el producto usa una de SU sede.
  const categorias = await (await request.get(`${BACKEND_URL}/categorias?sede_id=${sedeId}`)).json();
  const categoriaId = categorias[0].id;
  const r = await request.post(`${BACKEND_URL}/platillos`, {
    headers: cabecera,
    data: { nombre, precio, categoria_id: categoriaId, sede_id: sedeId, ...(imagenUrl ? { imagen_url: imagenUrl } : {}) },
  });
  if (!r.ok()) throw new Error(`No se pudo crear el producto ${nombre}: ${r.status()} ${await r.text()}`);
  const producto = await r.json();
  creados.push({ id: producto.id, sedeId, precio });
  return { id: producto.id, nombre, precio };
}

// SVG diminuto en data URI: no depende de la red ni de un archivo del repositorio.
const IMAGEN_PRUEBA =
  "data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='8' height='8'%3E%3Crect width='8' height='8' fill='%23c2410c'/%3E%3C/svg%3E";

async function prepararPedido(request, sedeId, { estado, imagenA } = {}) {
  const marca = sufijo();
  const a = await crearProducto(request, sedeId, `E2E Repetir A ${marca}`, 25, imagenA);
  const b = await crearProducto(request, sedeId, `E2E Repetir B ${marca}`, 18.5);
  const cliente = await registrarClienteApi(request, "repetir");
  const crear = await request.post(`${BACKEND_URL}/pedidos`, {
    headers: { Authorization: `Bearer ${cliente.token}` },
    data: {
      sede_id: sedeId,
      modalidad: "RECOJO",
      items: [
        { producto_id: a.id, cantidad: 2, nota: "sin ají" },
        { producto_id: b.id, cantidad: 1 },
      ],
    },
  });
  if (!crear.ok()) throw new Error(`No se pudo crear el pedido: ${crear.status()} ${await crear.text()}`);
  const pedido = await crear.json();
  if (estado) await avanzarEstadoPedido(request, cabecera.Authorization.replace("Bearer ", ""), pedido.id, estado);
  return { cliente, pedido, a, b };
}

async function ponerAgotado(request, producto, agotado) {
  const r = await request.patch(`${BACKEND_URL}/platillos/${producto.id}/agotado`, {
    headers: cabecera,
    data: { agotado_manual: agotado },
  });
  if (!r.ok()) throw new Error(`No se pudo cambiar agotado de ${producto.nombre}: ${r.status()}`);
}

async function ponerPrecio(request, producto, precio) {
  const r = await request.put(`${BACKEND_URL}/platillos/${producto.id}`, { headers: cabecera, data: { precio } });
  if (!r.ok()) throw new Error(`No se pudo cambiar el precio de ${producto.nombre}: ${r.status()}`);
}

async function iniciarComoCliente(page, cliente) {
  await login(page, cliente);
  await page.waitForURL("/");
}

async function irARepetir(page, pedido) {
  await page.goto("/mi-cuenta");
  const fila = page.locator(`[data-pedido="${pedido.codigo}"]`);
  await expect(fila).toBeVisible();
  await fila.getByRole("button", { name: "Repetir pedido" }).click();
}

async function sedeDistinta(request, sedeId) {
  const sedes = await (await request.get(`${BACKEND_URL}/sedes`)).json();
  return sedes.find((s) => s.id !== sedeId).id;
}

test.beforeAll(async ({ request }) => {
  cabecera = await cabeceraSuperAdmin(request);
  sedeIds = (await (await request.get(`${BACKEND_URL}/sedes`)).json()).map((s) => s.id);
});

test.afterEach(async ({ request }) => {
  // Verifica que cada producto propio quedó como estaba y lo desactiva.
  for (const p of creados) {
    const lista = await (await request.get(`${BACKEND_URL}/platillos?sede_id=${p.sedeId}&activo=true`)).json();
    const actual = lista.find((x) => x.id === p.id);
    const ok = Boolean(actual) && Number(actual.precio) === Number(p.precio) && !actual.agotado_manual && !actual.agotado_auto;
    verificaciones.push({ id: p.id, ok });
    await request.patch(`${BACKEND_URL}/platillos/${p.id}/estado`, { headers: cabecera, data: { activo: false } });
  }
  creados = [];
  expect(verificaciones.filter((v) => !v.ok)).toEqual([]);
});

test.describe("Repetir pedido (HU-23)", () => {
  test("repite un pedido completo con cantidades y notas originales y sin avisos", async ({ page, request }) => {
    await elegirPrimeraSede(page);
    const sedeId = await sedeElegida(page);
    const { cliente, pedido, a, b } = await prepararPedido(request, sedeId);
    await iniciarComoCliente(page, cliente);

    await irARepetir(page, pedido);
    await expect(page).toHaveURL(/\/carrito$/);
    const lineas = page.getByRole("list", { name: "Platillos de tu pedido", exact: true }).getByRole("listitem");
    const lineaA = lineas.filter({ has: page.getByText(a.nombre, { exact: true }) });
    const lineaB = lineas.filter({ has: page.getByText(b.nombre, { exact: true }) });
    await expect(lineas).toHaveCount(2);
    await expect(lineaA).toBeVisible();
    await expect(lineaB).toBeVisible();
    await expect(lineaA.locator('[aria-live="polite"]')).toHaveText("2");
    await expect(lineaA.getByLabel(`Nota para ${a.nombre}`, { exact: true })).toHaveValue("sin ají");
    await expect(lineaB.locator('[aria-live="polite"]')).toHaveText("1");
    await expect(page.locator("[data-aviso-repetir]")).toHaveCount(0);
  });

  test("la imagen del producto aparece en el carrito y, sin imagen, se usa el placeholder", async ({ page, request }) => {
    await elegirPrimeraSede(page);
    const sedeId = await sedeElegida(page);
    const { cliente, pedido, a, b } = await prepararPedido(request, sedeId, { imagenA: IMAGEN_PRUEBA });
    await iniciarComoCliente(page, cliente);

    await irARepetir(page, pedido);
    await expect(page).toHaveURL(/\/carrito$/);
    const imagenA = page.locator(`img[alt="${a.nombre}"]`);
    await expect(imagenA).toHaveAttribute("src", IMAGEN_PRUEBA);
    // Sin imagen: no hay <img> y se ve el nombre con el icono de reemplazo que ya usa el carrito.
    await expect(page.locator(`img[alt="${b.nombre}"]`)).toHaveCount(0);
    await expect(page.getByText(b.nombre, { exact: true })).toBeVisible();
  });

  test("avisa de un producto agotado y no lo agrega", async ({ page, request }) => {
    await elegirPrimeraSede(page);
    const sedeId = await sedeElegida(page);
    const { cliente, pedido, a, b } = await prepararPedido(request, sedeId);
    await iniciarComoCliente(page, cliente);

    await ponerAgotado(request, b, true);
    try {
      await irARepetir(page, pedido);
      await expect(page).toHaveURL(/\/carrito$/);
      const aviso = page.locator("[data-aviso-repetir]");
      await expect(aviso).toContainText(`${b.nombre}: Agotado por ahora`);
      await expect(page.getByText(a.nombre, { exact: true })).toBeVisible();
      await expect(page.getByText(b.nombre, { exact: true })).toHaveCount(0);

      // El aviso se muestra una sola vez: al recargar ya no está.
      await page.reload();
      await expect(page.locator("[data-aviso-repetir]")).toHaveCount(0);
    } finally {
      await ponerAgotado(request, b, false);
    }
  });

  test("avisa del cambio de precio con el formato antes → ahora", async ({ page, request }) => {
    await elegirPrimeraSede(page);
    const sedeId = await sedeElegida(page);
    const { cliente, pedido, a } = await prepararPedido(request, sedeId);
    await iniciarComoCliente(page, cliente);

    await ponerPrecio(request, a, 30);
    try {
      await irARepetir(page, pedido);
      await expect(page).toHaveURL(/\/carrito$/);
      await expect(page.locator("[data-aviso-repetir]")).toContainText(/S\/\s*25\.00\s*→\s*S\/\s*30\.00/);
    } finally {
      await ponerPrecio(request, a, 25);
    }
  });

  test("pide confirmar el cambio de sede si el pedido es de otra sede", async ({ page, request }) => {
    await elegirPrimeraSede(page);
    const sedeActual = await sedeElegida(page);
    const otra = await sedeDistinta(request, sedeActual);
    const { cliente, pedido } = await prepararPedido(request, otra);
    await iniciarComoCliente(page, cliente);
    await page.goto("/");

    await irARepetir(page, pedido);
    await expect(page.getByText(/cambiará tu sede/)).toBeVisible();
    // Rechazar no cambia nada.
    await page.getByRole("button", { name: "No, dejar todo como está" }).click();
    await expect(page).toHaveURL(/\/mi-cuenta$/);
    expect(await sedeElegida(page)).toBe(sedeActual);

    await page.getByRole("button", { name: "Repetir pedido" }).first().click();
    await page.getByRole("button", { name: "Sí, continuar" }).click();
    await expect(page).toHaveURL(/\/carrito$/);
    expect(await sedeElegida(page)).toBe(otra);
  });

  test("pide confirmar el reemplazo si el carrito tiene productos de la misma sede", async ({ page, request }) => {
    await elegirPrimeraSede(page);
    const sedeId = await sedeElegida(page);
    const { cliente, pedido, a } = await prepararPedido(request, sedeId);
    await iniciarComoCliente(page, cliente);
    await page.goto("/");
    await agregarProductoDisponible(page, "Puca Picante");

    await irARepetir(page, pedido);
    await expect(page.getByText(/reemplazará los productos/)).toBeVisible();
    await page.getByRole("button", { name: "No, dejar todo como está" }).click();
    await page.goto("/carrito");
    await expect(page.getByText("Puca Picante", { exact: true })).toBeVisible();

    await irARepetir(page, pedido);
    await page.getByRole("button", { name: "Sí, continuar" }).click();
    await expect(page).toHaveURL(/\/carrito$/);
    await expect(page.getByText(a.nombre, { exact: true })).toBeVisible();
    await expect(page.getByText("Puca Picante", { exact: true })).toHaveCount(0);
  });

  test("con el carrito vacío en la misma sede carga directo, sin confirmación", async ({ page, request }) => {
    await elegirPrimeraSede(page);
    const sedeId = await sedeElegida(page);
    const { cliente, pedido, a } = await prepararPedido(request, sedeId);
    await iniciarComoCliente(page, cliente);

    await irARepetir(page, pedido);
    await expect(page).toHaveURL(/\/carrito$/);
    await expect(page.getByText(a.nombre, { exact: true })).toBeVisible();
  });

  test("se puede repetir un pedido cancelado", async ({ page, request }) => {
    await elegirPrimeraSede(page);
    const sedeId = await sedeElegida(page);
    const { cliente, pedido, a } = await prepararPedido(request, sedeId, { estado: "CANCELADO" });
    await iniciarComoCliente(page, cliente);

    await page.goto("/mi-cuenta");
    await expect(page.locator(`[data-pedido="${pedido.codigo}"]`).getByText("Cancelado", { exact: true })).toBeVisible();
    await irARepetir(page, pedido);
    await expect(page).toHaveURL(/\/carrito$/);
    await expect(page.getByText(a.nombre, { exact: true })).toBeVisible();
  });

  test("si ningún producto está disponible informa y no cambia carrito ni sede", async ({ page, request }) => {
    await elegirPrimeraSede(page);
    const sedeActual = await sedeElegida(page);
    const otra = await sedeDistinta(request, sedeActual);
    const { cliente, pedido, a, b } = await prepararPedido(request, otra);
    await iniciarComoCliente(page, cliente);
    await page.goto("/");
    await agregarProductoDisponible(page, "Puca Picante");

    await ponerAgotado(request, a, true);
    await ponerAgotado(request, b, true);
    try {
      await irARepetir(page, pedido);
      await expect(page.getByText(/No pudimos repetir este pedido/)).toBeVisible();
      await expect(page.getByRole("button", { name: "Sí, continuar" })).toHaveCount(0);
      await expect(page).toHaveURL(/\/mi-cuenta$/);
      expect(await sedeElegida(page)).toBe(sedeActual);
      await page.goto("/carrito");
      await expect(page.getByText("Puca Picante", { exact: true })).toBeVisible();
    } finally {
      await ponerAgotado(request, a, false);
      await ponerAgotado(request, b, false);
    }
  });
});
