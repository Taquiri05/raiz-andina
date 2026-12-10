/** @jest-environment jsdom */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AsistenteRaiz from "@/components/chatbot/AsistenteRaiz";
import api from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { useSedeStore } from "@/store/sedeStore";

jest.mock("@/services/api", () => ({
  __esModule: true,
  default: { get: jest.fn(), post: jest.fn() },
  getErrorMessage: () => "El asistente no está disponible.",
}));
jest.mock("@/store/authStore", () => ({ useAuthStore: jest.fn() }));
jest.mock("@/store/sedeStore", () => ({ useSedeStore: jest.fn() }));

function mostrar(ruta = "/", rol = null) {
  useAuthStore.mockImplementation((selector) => selector({ usuario: rol ? { rol } : null }));
  useSedeStore.mockImplementation((selector) => selector({ sedeId: 1 }));
  return render(<MemoryRouter initialEntries={[ruta]}><AsistenteRaiz /></MemoryRouter>);
}

beforeEach(() => {
  jest.clearAllMocks();
  api.get.mockResolvedValue({ data: { habilitado: true } });
});

test("elige únicamente páginas y roles autorizados", () => {
  const { unmount } = mostrar("/checkout/pago");
  expect(api.get).not.toHaveBeenCalled();
  unmount();
  mostrar("/", "MOZO");
  expect(api.get).not.toHaveBeenCalled();
});

test("consulta, minimiza y reabre con su historial", async () => {
  api.post.mockResolvedValue({ data: { conversacion: "sesion-prueba", mensaje: "Hay puca picante.",
    productos: [{ id: 1, nombre: "Puca", precio: "15", disponible: true,
      imagen: "https://res.cloudinary.com/demo/puca.png" }] } });
  mostrar();
  fireEvent.click(await screen.findByRole("button", { name: "Abrir Asistente Raíz Andina" }));
  fireEvent.change(screen.getByLabelText("Escribe tu consulta"), { target: { value: "¿Qué platos hay?" } });
  fireEvent.click(screen.getByRole("button", { name: "Enviar consulta" }));
  await screen.findByText("Hay puca picante.");
  expect(api.post).toHaveBeenCalledWith("/chatbot/conversacion", expect.objectContaining({ sede_id: 1 }), expect.anything());
  fireEvent.click(screen.getByRole("button", { name: "Minimizar" }));
  fireEvent.click(screen.getByRole("button", { name: "Abrir Asistente Raíz Andina" }));
  expect(screen.getByText("Hay puca picante.")).not.toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Nueva conversación" }));
  expect(screen.queryByText("Hay puca picante.")).toBeNull();
});

test("respeta la opción de desactivación", async () => {
  api.get.mockResolvedValue({ data: { habilitado: false } });
  mostrar();
  await waitFor(() => expect(api.get).toHaveBeenCalled());
  expect(screen.queryByRole("button", { name: "Abrir Asistente Raíz Andina" })).toBeNull();
});


test("distingue las cantidades y el saldo de cada alternativa", async () => {
  const plato = { id: 1, nombre: "Puca", precio: "15", disponible: true, cantidad: 2, subtotal: "30",
    descripcion: "Plato tradicional", imagen: "https://res.cloudinary.com/demo/puca.png" };
  api.post.mockResolvedValue({ data: {
    conversacion: "sesion-prueba", mensaje: "Opciones para dos personas.",
    productos: [plato], total: "30",
    alternativas: [
      { productos: [plato], personas: 2, total: "30", restante: "20" },
      { productos: [{ ...plato, cantidad: 1, subtotal: "15" }], personas: 1, total: "15", restante: "35" },
    ],
  } });
  mostrar();
  fireEvent.click(await screen.findByRole("button", { name: "Abrir Asistente Raíz Andina" }));
  fireEvent.change(screen.getByLabelText("Escribe tu consulta"), { target: { value: "Tengo 50 soles" } });
  fireEvent.click(screen.getByRole("button", { name: "Enviar consulta" }));
  const primera = within(await screen.findByRole("region", { name: "Opción 1" }));
  const segunda = within(screen.getByRole("region", { name: "Opción 2" }));
  expect(primera.getByText(/× 2 · Subtotal/)).not.toBeNull();
  expect(segunda.getByText(/× 1 · Subtotal/)).not.toBeNull();
  expect(primera.getByText(/Presupuesto restante.*20/)).not.toBeNull();
  expect(segunda.getByText(/Presupuesto restante.*35/)).not.toBeNull();
  expect(screen.getAllByText(/^Total ·/)).toHaveLength(2);
});
