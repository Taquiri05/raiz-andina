import { test, expect } from "@playwright/test";
import {
  agregarProductoDisponible,
  completarCheckoutInvitado,
  elegirPrimeraSede,
  emailUnico,
  login,
  crearMesaDeReserva,
  crearPedidoPagadoEnvejecido,
  ejecutarAlertaDemora,
  limpiarSalon,
  prepararClienteConCupon,
  apagarCuponDeCatalogo,
} from "./helpers";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";

test.use({
  viewport: { width: 360, height: 740 },
  isMobile: true,
  hasTouch: true,
});

// El DOCUMENTO nunca puede exceder el viewport. Solo se admite desplazamiento dentro
// de regiones marcadas `data-scroll-interno`, y estas no deben ensanchar la página.
async function expectSinDesbordeHorizontal(page) {
  await expect
    .poll(() =>
      page.evaluate(() => {
        const dentroDeScrollInterno = (elemento) => Boolean(elemento.closest("[data-scroll-interno]"));
        const visible = (elemento) => {
          const estilo = window.getComputedStyle(elemento);
          const rect = elemento.getBoundingClientRect();
          return estilo.display !== "none" && estilo.visibility !== "hidden" && rect.width > 0;
        };
        const fuera = [...document.querySelectorAll("a, button, input, textarea, select")].filter((elemento) => {
          // Un control dentro de un contenedor `inert` (diapositivas del carrusel que no se ven) no es interactivo.
          if (dentroDeScrollInterno(elemento) || elemento.closest("[inert]") || !visible(elemento)) return false;
          const rect = elemento.getBoundingClientRect();
          return rect.left < -1 || rect.right > window.innerWidth + 1;
        });
        // Quien ensancha el documento (diagnóstico): elementos visibles fuera de 360 px y fuera de regiones con desplazamiento propio.
        const anchos = [...document.querySelectorAll("body *")]
          .filter((elemento) => !dentroDeScrollInterno(elemento) && visible(elemento) && elemento.getBoundingClientRect().right > 360.5)
          .slice(0, 4)
          .map((elemento) => `${elemento.tagName.toLowerCase()}.${String(elemento.className).slice(0, 80)} «${(elemento.textContent || "").trim().slice(0, 40)}» right=${Math.round(elemento.getBoundingClientRect().right)}`);
        return {
          anchoDocumento: document.documentElement.scrollWidth,
          anchoViewport: window.innerWidth,
          elementosFuera: fuera.length,
          culpables: fuera.length || document.documentElement.scrollWidth > 360 ? [...fuera.slice(0, 3).map((e) => `${e.tagName.toLowerCase()} «${(e.textContent || e.getAttribute("aria-label") || "").trim().slice(0, 40)}»`), ...anchos] : [],
        };
      })
    )
    .toEqual(expect.objectContaining({ anchoDocumento: 360, anchoViewport: 360, elementosFuera: 0 }));
}

async function expectObjetivoTactil(page, nombre) {
  const caja = await page.getByRole("button", { name: nombre }).first().boundingBox();
  expect(caja?.height).toBeGreaterThanOrEqual(44);
}

test.describe("Calidad móvil a 360 px", () => {
  test("un invitado completa su primer pedido sin desbordes ni controles cortados", async ({ page }) => {
    await elegirPrimeraSede(page);
    await expect(page).toHaveURL("/");
    await expectSinDesbordeHorizontal(page);

    await agregarProductoDisponible(page);
    await expectSinDesbordeHorizontal(page);

    await page.goto("/carrito");
    await expect(page.getByRole("heading", { name: "Tu pedido" })).toBeVisible();
    await expectObjetivoTactil(page, "Continuar al pago");
    await expectSinDesbordeHorizontal(page);

    await completarCheckoutInvitado(page, {
      nombre: "Invitada móvil",
      telefono: "987654321",
      email: emailUnico("movil"),
    });

    await expect(page).toHaveURL(/\/pedido\/confirmacion\?codigo=RAIZ-/);
    await expectObjetivoTactil(page, "Pagar ahora");
    await expectSinDesbordeHorizontal(page);

    const codigo = (await page.getByText(/RAIZ-[A-Z0-9]{6}/).textContent()).trim();
    await page.getByRole("button", { name: "Pagar ahora" }).click();
    await expect(page).toHaveURL(/\/checkout\/pago\?codigo=RAIZ-/);
    await expect(page.getByRole("heading", { name: "Pago de tu pedido", exact: true })).toBeVisible();
    await expectSinDesbordeHorizontal(page);

    await page.goto(`/pedido/${codigo}/seguimiento`);
    await expect(page.getByRole("heading", { name: "Seguimiento de pedido" })).toBeVisible();
    await expectSinDesbordeHorizontal(page);

    await page.goto("/login");
    await expectSinDesbordeHorizontal(page);
    await page.goto("/registro");
    await expectSinDesbordeHorizontal(page);
  });

  test("las pestañas del administrador de sede caben a 360 px con la insignia de alertas", async ({ page, request }) => {
    await crearPedidoPagadoEnvejecido(request, 1);
    await ejecutarAlertaDemora(request);
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await expect(page).toHaveURL("/admin/sede/pedidos");
    for (const seccion of ["productos", "pedidos", "inventario", "mesas", "alertas", "reportes", "categorias", "portada"]) {
      await page.goto(`/admin/sede/${seccion}`);
      await expect(page.locator("main")).toBeVisible();
      await expect(page.locator("[data-contador-alertas]")).toBeVisible();
      await expectSinDesbordeHorizontal(page);
    }
  });

  test("la pestaña de inventario del administrador cabe a 360 px", async ({ page }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await expect(page).toHaveURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/inventario");
    await expect(page.getByRole("heading", { name: "Inventario de la sede" })).toBeVisible();
    await expectObjetivoTactil(page, "Nuevo insumo");
    await expectSinDesbordeHorizontal(page);
  });



  test("las reservas caben a 360 px despues de elegir la sede", async ({ page, request }) => {
    await crearMesaDeReserva(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);

    await page.goto("/reservas");
    await expectObjetivoTactil(page, "Elegir sede");
    await expectSinDesbordeHorizontal(page);
    await page.getByRole("button", { name: "Elegir sede" }).click();
    await page.getByRole("heading", { level: 3 }).first().click();
    await expect(page).toHaveURL("/reservas");
    await expect(page.getByText(/Reservando en:/)).toBeVisible();
    await expectObjetivoTactil(page, "Consultar disponibilidad");
    await expectObjetivoTactil(page, "Confirmar reserva");
    await expectSinDesbordeHorizontal(page);
  });

  test("el KDS cabe en una tablet de 768 px", async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 768, height: 1024 } });
    const page = await context.newPage();

    await login(page, CUENTAS_SEMILLA.COCINA_1);
    await expect(page).toHaveURL("/cocina");
    await expect(page.getByRole("heading", { name: "Recibido" })).toBeVisible();

    const medidas = await page.evaluate(() => ({
      anchoDocumento: document.documentElement.scrollWidth,
      anchoViewport: window.innerWidth,
    }));
    expect(medidas.anchoDocumento).toBeLessThanOrEqual(medidas.anchoViewport);
    await context.close();
  });

  test("las alertas de pedido demorado caben a 360 px y se anuncian al administrador", async ({ page, request }) => {
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/alertas");
    await expect(page.getByRole("heading", { name: "Alertas de pedidos demorados" })).toBeVisible();

    const pedido = await crearPedidoPagadoEnvejecido(request, 1);
    await ejecutarAlertaDemora(request);

    const aviso = page.locator("[data-alerta-nueva]");
    await expect(aviso).toContainText(pedido.codigo);
    await expect(page.locator(`[data-alerta-demora="${pedido.codigo}"]`)).toBeVisible();
    const cerrar = await aviso.getByRole("button", { name: "Cerrar" }).boundingBox();
    expect(cerrar?.height).toBeGreaterThanOrEqual(44);
    await expectSinDesbordeHorizontal(page);
  });
  test("el panel del Mozo y el de mesas del administrador caben a 360 px", async ({ page, request }) => {
    await limpiarSalon(request, CUENTAS_SEMILLA.MOZO_1, CUENTAS_SEMILLA.COCINA_1);
    await login(page, CUENTAS_SEMILLA.MOZO_1);
    await page.waitForURL("/mozo");
    await expect(page.locator("[data-mesa]").first()).toBeVisible();
    await expectSinDesbordeHorizontal(page);

    const mesa = page.locator('[data-mesa][data-estado="LIBRE"]').first();
    const numero = await mesa.getAttribute("data-mesa");
    await mesa.click();
    const dialogo = page.getByRole("dialog", { name: `Mesa ${numero}` });
    const abrir = await dialogo.getByRole("button", { name: "Abrir cuenta" }).boundingBox();
    expect(abrir?.height).toBeGreaterThanOrEqual(44);
    await dialogo.getByRole("button", { name: "Abrir cuenta" }).click();
    await dialogo.getByRole("button", { name: "Agregar pedido" }).click();
    await expect(dialogo.locator("[data-platillo]").first()).toBeVisible();
    await expectSinDesbordeHorizontal(page);
    await dialogo.getByRole("button", { name: "Volver" }).click();
    await dialogo.getByRole("button", { name: "Cerrar cuenta" }).click();
    await dialogo.getByRole("button", { name: "Registrar cobro y cerrar" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);

    await page.getByRole("button", { name: "Salir" }).click();
    await login(page, CUENTAS_SEMILLA.ADMIN_SEDE_1);
    await page.waitForURL("/admin/sede/pedidos");
    await page.goto("/admin/sede/mesas");
    await expect(page.getByRole("heading", { name: "Mesas de la sede" })).toBeVisible();
    await expect(page.locator("[data-mesa-sede]").first()).toBeVisible();
    await expectSinDesbordeHorizontal(page);
  });
  test("Mis puntos, el cupón del carrito y el programa del administrador caben a 360 px", async ({ page, request }) => {
    const { cliente, catalogoId, codigo } = await prepararClienteConCupon(request);
    try {
      await login(page, cliente);
      await page.waitForURL("/");
      await page.goto("/mi-cuenta");
      const seccion = page.locator('[data-seccion="puntos"]');
      await expect(seccion.locator("[data-saldo-puntos]")).toBeVisible();
      await expectSinDesbordeHorizontal(page);
      const canjear = await seccion.getByRole("button", { name: "Canjear" }).first().boundingBox();
      expect(canjear?.height).toBeGreaterThanOrEqual(44);

      await elegirPrimeraSede(page);
      await page.waitForURL("/");
      await agregarProductoDisponible(page);
      await page.goto("/carrito");
      const bloque = page.locator('[data-seccion="cupon-checkout"]');
      await bloque.getByRole("button", { name: new RegExp(codigo) }).click();
      await expect(page.locator("[data-descuento-cupon]")).toBeVisible();
      await expectSinDesbordeHorizontal(page);
      const quitar = await bloque.getByRole("button", { name: "Quitar cupón" }).boundingBox();
      expect(quitar?.height).toBeGreaterThanOrEqual(44);
    } finally {
      await apagarCuponDeCatalogo(request, catalogoId);
    }

    await page.evaluate(() => window.localStorage.clear());
    await login(page, CUENTAS_SEMILLA.SUPER_ADMIN);
    await page.waitForURL("/super-admin/sedes");
    await page.goto("/super-admin/fidelizacion");
    await expect(page.getByRole("heading", { name: "Programa de fidelización" })).toBeVisible();
    await expectSinDesbordeHorizontal(page);
    await page.getByRole("button", { name: "Nuevo cupón" }).click();
    await expect(page.getByRole("dialog", { name: "Nuevo cupón" })).toBeVisible();
    await expectSinDesbordeHorizontal(page);
  });
});
