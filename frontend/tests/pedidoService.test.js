/** @jest-environment jsdom */

import api, { getErrorMessage } from "@/services/api";
import { pedidoService } from "@/services/pedidoService";
import { useAuthStore } from "@/store/authStore";

const adapterOriginal = api.defaults.adapter;
const envOriginal = api.defaults.env;
const transporte = jest.fn();

beforeEach(() => {
  useAuthStore.getState().logout();
  transporte.mockReset();
  transporte.mockImplementation(async (config) => ({ data: { id: 17 }, status: 200, config }));
  api.defaults.adapter = transporte;
});

afterEach(() => {
  api.defaults.adapter = adapterOriginal;
  api.defaults.env = envOriginal;
  jest.restoreAllMocks();
});

test("crea el pedido con el cuerpo previsto y añade la sesión al transporte", async () => {
  useAuthStore.getState().login({
    usuario: { rol: "CLIENTE" }, access_token: "acceso-de-prueba", refresh_token: "renovacion-de-prueba",
  });
  const datos = { modalidad: "RECOJO", sede_id: 2, items: [{ producto_id: 14, cantidad: 2 }] };
  await expect(pedidoService.crear(datos)).resolves.toEqual({ id: 17 });
  const [config] = transporte.mock.calls[0];
  expect(config).toMatchObject({ url: "/pedidos", method: "post", baseURL: "https://api.example.invalid/api" });
  expect(JSON.parse(config.data)).toEqual(datos);
  expect(config.headers.get("Authorization")).toBe("Bearer acceso-de-prueba");
});

test("paginar el historial respeta los nombres que espera la API", async () => {
  await pedidoService.listarMisPedidos();
  await pedidoService.listarMisPedidos(3, 25);
  expect(transporte.mock.calls.map(([{ url, method, params }]) => ({ url, method, params }))).toEqual([
    { url: "/pedidos/mis-pedidos", method: "get", params: { pagina: 1, por_pagina: 10 } },
    { url: "/pedidos/mis-pedidos", method: "get", params: { pagina: 3, por_pagina: 25 } },
  ]);
});

test("el servicio envía el nuevo estado por PATCH con fetch simulado", async () => {
  const fetch = jest.fn().mockResolvedValue({
    status: 200,
    statusText: "OK",
    headers: { "content-type": "application/json" },
    text: async () => JSON.stringify({ estado: "EN_PREPARACION" }),
  });
  api.defaults.adapter = "fetch";
  api.defaults.env = { ...envOriginal, fetch, Request: null, Response: null };

  await expect(pedidoService.cambiarEstado(17, "EN_PREPARACION")).resolves.toEqual({ estado: "EN_PREPARACION" });
  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, opciones] = fetch.mock.calls[0];
  expect(url).toBe("https://api.example.invalid/api/pedidos/17/estado");
  expect(opciones.method).toBe("PATCH");
  expect(JSON.parse(opciones.body)).toEqual({ estado: "EN_PREPARACION" });
});

test("la cancelación de invitado envía el token de seguimiento y la autenticada puede omitirlo", async () => {
  await pedidoService.cancelarCliente(17, "seguimiento-de-prueba");
  await pedidoService.cancelarCliente(17);
  const [[invitado], [autenticado]] = transporte.mock.calls;
  expect(invitado).toMatchObject({ url: "/pedidos/17/cancelar-cliente", method: "post" });
  expect(invitado.headers.get("X-Seguimiento-Token")).toBe("seguimiento-de-prueba");
  expect(autenticado.headers.has("X-Seguimiento-Token")).toBe(false);
});

test("ante un 401 recuperable vuelve a intentar una sola vez con el acceso renovado", async () => {
  useAuthStore.getState().login({
    usuario: { rol: "CLIENTE" }, access_token: "vencido-de-prueba", refresh_token: "renovacion-de-prueba",
  });
  const refrescar = jest.spyOn(useAuthStore.getState(), "refrescarToken").mockImplementation(async () => {
    useAuthStore.setState({ accessToken: "vigente-de-prueba" });
    return "vigente-de-prueba";
  });
  const accesos = [];
  transporte.mockImplementationOnce(async (config) => {
    accesos.push(config.headers.get("Authorization"));
    throw Object.assign(new Error("Sesión vencida"), { response: { status: 401 }, config });
  }).mockImplementationOnce(async (config) => {
    accesos.push(config.headers.get("Authorization"));
    return { data: { id: 17 }, status: 200, config };
  });

  await expect(pedidoService.repetir(17)).resolves.toEqual({ id: 17 });
  expect(refrescar).toHaveBeenCalledTimes(1);
  expect(accesos).toEqual(["Bearer vencido-de-prueba", "Bearer vigente-de-prueba"]);
});

test("prioriza el error de negocio y oculta el detalle técnico de fallos de red y servidor", () => {
  expect(getErrorMessage({ response: { status: 409, data: { error: "El pedido ya fue entregado." } } }))
    .toBe("El pedido ya fue entregado.");
  expect(getErrorMessage({ code: "ERR_NETWORK" })).toMatch(/Revisa tu conexión/);
  expect(getErrorMessage({ response: { status: 500 }, message: "detalle técnico" }))
    .toMatch(/no está disponible/);
  expect(getErrorMessage({ response: { status: 403 } })).toBe("No tienes permiso para realizar esta acción.");
});
