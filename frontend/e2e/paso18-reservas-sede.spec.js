import { test, expect } from "@playwright/test";
import { crearMesaDeReserva } from "./helpers";
import { CUENTAS_SEMILLA } from "./cuentas-semilla";

test("un invitado elige sede y completa una reserva", async ({ page, request }) => {
  await crearMesaDeReserva(request, CUENTAS_SEMILLA.ADMIN_SEDE_1);
  const fecha = new Date(Date.now() + 3 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);

  await page.goto("/reservas");
  await expect(page.getByRole("heading", { name: "Elige una sede para reservar" })).toBeVisible();
  await page.getByRole("button", { name: "Elegir sede" }).click();

  const primeraSede = page.getByRole("heading", { level: 3 }).first();
  await primeraSede.click();
  await expect(page).toHaveURL("/reservas");
  await expect(page.getByText(/Reservando en:/)).toBeVisible();

  await page.getByLabel("Nombre completo").fill("Invitado Reservas E2E");
  await page.getByLabel("Teléfono de contacto").fill("987654321");
  await page.getByLabel("Fecha").fill(fecha);
  await page.locator('[data-hora-slot="19:00"]').click();
  await page.getByLabel("Número de personas").fill("4");
  await page.getByRole("button", { name: "Consultar disponibilidad" }).click();
  await expect(page.getByRole("status")).toContainText("Hay mesas disponibles");

  await page.getByRole("button", { name: "Confirmar reserva" }).click();
  await expect(page.getByRole("heading", { name: "¡Reserva confirmada!" })).toBeVisible();
});
