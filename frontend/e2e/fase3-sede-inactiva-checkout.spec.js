// =============================================================================
// e2e/fase3-sede-inactiva-checkout.spec.js
// Pedido en una sede desactivada (HU-48 CA2): el checkout muestra el aviso y "Elegir otra sede".
// Usa UNA sede de prueba de nombre fijo (se crea una sola vez y se reutiliza) que SIEMPRE
// queda desactivada al terminar, para que nunca se acumulen sedes ni aparezca en /elegir-sede.
// =============================================================================
import { test, expect } from "@playwright/test";
import {
  BACKEND_URL,
  agregarProductoDisponible,
  cabeceraSuperAdmin,
  completarCheckoutInvitado,
  emailUnico,
} from "./helpers";

const NOMBRE_SEDE = "E2E Sede Inactiva (no usar)";
const NOMBRE_PRODUCTO = "E2E Producto Sede Inactiva";

let cabecera;
let sedeId;

async function cambiarEstadoSede(request, activa) {
  const r = await request.patch(`${BACKEND_URL}/sedes/${sedeId}/estado`, { headers: cabecera, data: { activa } });
  if (!r.ok()) throw new Error(`No se pudo poner la sede de prueba en activa=${activa}: ${r.status()}`);
}

/** Crea la sede de prueba solo si no existe; si existe, la reactiva. Devuelve su id. */
async function prepararSedeDePrueba(request) {
  const sedes = await (await request.get(`${BACKEND_URL}/sedes/admin`, { headers: cabecera })).json();
  let sede = sedes.find((s) => s.nombre === NOMBRE_SEDE);
  if (!sede) {
    const alta = await request.post(`${BACKEND_URL}/sedes`, {
      headers: cabecera,
      data: { nombre: NOMBRE_SEDE, direccion: "Jr. E2E 999, Ayacucho", hora_apertura: "08:00", hora_cierre: "23:00" },
    });
    if (!alta.ok()) throw new Error(`No se pudo crear la sede de prueba: ${alta.status()} ${await alta.text()}`);
    sede = await alta.json();
  }
  sedeId = sede.id;
  await cambiarEstadoSede(request, true);
  return sedeId;
}

/** Garantiza un producto propio activo en la sede de prueba; lo crea solo si falta. */
async function asegurarProducto(request) {
  for (const activo of ["true", "false"]) {
    const lista = await (await request.get(`${BACKEND_URL}/platillos?sede_id=${sedeId}&activo=${activo}`)).json();
    const existente = lista.find((p) => p.nombre === NOMBRE_PRODUCTO);
    if (existente) {
      if (activo === "false") {
        await request.patch(`${BACKEND_URL}/platillos/${existente.id}/estado`, { headers: cabecera, data: { activo: true } });
      }
      return;
    }
  }
  const categorias = await (await request.get(`${BACKEND_URL}/categorias?sede_id=${sedeId}`)).json();
  const alta = await request.post(`${BACKEND_URL}/platillos`, {
    headers: cabecera,
    data: { nombre: NOMBRE_PRODUCTO, precio: 12, categoria_id: categorias[0].id, sede_id: sedeId },
  });
  if (!alta.ok()) throw new Error(`No se pudo crear el producto de prueba: ${alta.status()} ${await alta.text()}`);
}

test.beforeAll(async ({ request }) => {
  cabecera = await cabeceraSuperAdmin(request);
});

test.afterAll(async ({ request }) => {
  // Red de seguridad: la sede de prueba nunca queda activa.
  if (sedeId) await cambiarEstadoSede(request, false);
});

test("si la sede se desactiva antes de confirmar, el checkout avisa y ofrece elegir otra sede", async ({ page, request }) => {
  try {
    await prepararSedeDePrueba(request);
    await asegurarProducto(request);

    await page.goto("/elegir-sede");
    await page.getByRole("heading", { name: NOMBRE_SEDE }).click();
    await expect(page).toHaveURL("/");
    await agregarProductoDisponible(page, NOMBRE_PRODUCTO);

    await cambiarEstadoSede(request, false); // la desactiva el SUPER_ADMIN mientras el cliente arma su pedido

    await page.goto("/carrito");
    await expect(page.getByText(NOMBRE_PRODUCTO, { exact: true })).toBeVisible();
    await completarCheckoutInvitado(page, {
      nombre: "Invitado Sede Inactiva",
      telefono: "987654321",
      email: emailUnico("sede-inactiva"),
    });

    const aviso = page.locator("[data-sede-inactiva]");
    await expect(aviso).toContainText("Esa sede ya no está disponible.");
    // El carrito sigue intacto: no se vació automáticamente.
    await expect(page.getByText(NOMBRE_PRODUCTO, { exact: true })).toBeVisible();

    await page.getByRole("link", { name: "Elegir otra sede" }).click();
    await expect(page).toHaveURL(/\/elegir-sede$/);
    // La sede desactivada ya no se ofrece.
    await expect(page.getByRole("heading", { name: NOMBRE_SEDE })).toHaveCount(0);
  } finally {
    if (sedeId) await cambiarEstadoSede(request, false);
  }
});
