/** @jest-environment jsdom */

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { Modal } from "@/components/admin/AdminCards";
import { ProtectedRoute } from "@/components/layout/ProtectedRoute";
import { BotonUbicacion } from "@/components/pedido/BotonUbicacion";
import { useAuthStore } from "@/store/authStore";
import { ROLES, ROLES_PANEL_SEDE } from "@/utils/constants";

const geolocalizacionOriginal = Object.getOwnPropertyDescriptor(navigator, "geolocation");
const fetchOriginal = Object.getOwnPropertyDescriptor(globalThis, "fetch");

beforeEach(() => {
  useAuthStore.getState().logout();
});

afterEach(() => {
  jest.restoreAllMocks();
  if (geolocalizacionOriginal) Object.defineProperty(navigator, "geolocation", geolocalizacionOriginal);
  else delete navigator.geolocation;
  if (fetchOriginal) Object.defineProperty(globalThis, "fetch", fetchOriginal);
  else delete globalThis.fetch;
});

function LoginDestino() {
  const { state } = useLocation();
  return <h1>Ingresar para continuar a {state?.from}</h1>;
}

function renderizarRuta(roles) {
  render(
    <MemoryRouter initialEntries={["/panel"]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Routes>
        <Route path="/" element={<h1>Inicio</h1>} />
        <Route path="/login" element={<LoginDestino />} />
        <Route element={<ProtectedRoute roles={roles} />}>
          <Route path="/panel" element={<h1>Panel de sede</h1>} />
        </Route>
      </Routes>
    </MemoryRouter>
  );
}

test("sin sesión pide iniciar sesión y conserva la ruta de regreso", () => {
  renderizarRuta(ROLES_PANEL_SEDE);
  expect(screen.getByRole("heading", { name: "Ingresar para continuar a /panel" })).toBeInTheDocument();
});

test.each([ROLES.COCINA, ROLES.ADMIN_SEDE])("el rol %s puede abrir el panel de sede", (rol) => {
  useAuthStore.getState().login({ usuario: { rol } });
  renderizarRuta(ROLES_PANEL_SEDE);
  expect(screen.getByRole("heading", { name: "Panel de sede" })).toBeInTheDocument();
});

test("un cliente con sesión queda fuera del panel operativo", () => {
  useAuthStore.getState().login({ usuario: { rol: ROLES.CLIENTE } });
  renderizarRuta(ROLES_PANEL_SEDE);
  expect(screen.getByRole("heading", { name: "Inicio" })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Panel de sede" })).not.toBeInTheDocument();
});

test("una ruta de sesión sin lista de roles permite al cliente autenticado", () => {
  useAuthStore.getState().login({ usuario: { rol: ROLES.CLIENTE } });
  renderizarRuta();
  expect(screen.getByRole("heading", { name: "Panel de sede" })).toBeInTheDocument();
});

function simularUbicacion(getCurrentPosition, fetch) {
  Object.defineProperty(navigator, "geolocation", { configurable: true, value: { getCurrentPosition } });
  Object.defineProperty(globalThis, "fetch", { configurable: true, value: fetch });
}

test("la geolocalización hace un solo fetch simulado y entrega la dirección para revisar", async () => {
  const getCurrentPosition = jest.fn((ok) => ok({ coords: { latitude: -13.16, longitude: -74.22 } }));
  const fetch = jest.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ address: { road: "Jr. Lima", house_number: "123", city: "Ayacucho" } }),
  });
  const onDireccion = jest.fn();
  simularUbicacion(getCurrentPosition, fetch);
  render(<BotonUbicacion onDireccion={onDireccion} />);

  fireEvent.click(screen.getByRole("button", { name: /usar mi ubicación actual/i }));
  await waitFor(() => expect(onDireccion).toHaveBeenCalledWith("Jr. Lima 123, Ayacucho"));
  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, opciones] = fetch.mock.calls[0];
  expect(new URL(url).searchParams.get("lat")).toBe("-13.16");
  expect(opciones.headers.Accept).toBe("application/json");
  expect(screen.getByRole("status")).toHaveTextContent(/revísala antes de continuar/i);
});

test("si se deniega la ubicación, ofrece escribir la dirección y no consulta el servicio", async () => {
  const fetch = jest.fn();
  const onDireccion = jest.fn();
  simularUbicacion((_ok, error) => error({ code: 1 }), fetch);
  render(<BotonUbicacion onDireccion={onDireccion} />);

  fireEvent.click(screen.getByRole("button", { name: /usar mi ubicación actual/i }));
  await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(/escribe tu dirección a mano/i));
  expect(fetch).not.toHaveBeenCalled();
  expect(onDireccion).not.toHaveBeenCalled();
});

test("el diálogo tiene nombre accesible, se cierra con Escape y devuelve el foco", () => {
  const onClose = jest.fn();
  const vista = (open) => (
    <>
      <button>Abrir ajustes</button>
      <Modal open={open} onClose={onClose} title="Ajustar stock">
        <input aria-label="Cantidad" />
      </Modal>
    </>
  );
  const { rerender } = render(vista(false));
  const abrir = screen.getByRole("button", { name: "Abrir ajustes" });
  abrir.focus();
  rerender(vista(true));

  expect(screen.getByRole("dialog", { name: "Ajustar stock" })).toBeInTheDocument();
  screen.getByRole("textbox", { name: "Cantidad" }).focus();
  fireEvent.keyDown(document, { key: "Escape" });
  expect(onClose).toHaveBeenCalledTimes(1);
  rerender(vista(false));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(abrir).toHaveFocus();
});
