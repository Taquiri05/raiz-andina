/** @jest-environment jsdom */

import { useCarritoStore } from "@/store/carritoStore";
import { useCartStore } from "@/store/cartStore";

const puca = { id: 14, nombre: "Puca picante", precio: "12.50" };
const chicha = { id: 20, nombre: "Chicha", precio: "4.20" };

beforeEach(() => {
  useCarritoStore.getState().vaciarCarrito();
  useCartStore.getState().limpiarCarrito();
  localStorage.clear();
});

test("el carrito agrupa productos y calcula unidades y subtotal con precios de la API", () => {
  const { agregarItem, totalItems, subtotal } = useCarritoStore.getState();
  agregarItem(puca, 1);
  agregarItem(puca, 1);
  agregarItem(chicha, 1);

  expect(useCarritoStore.getState().items).toHaveLength(2);
  expect(totalItems()).toBe(3);
  expect(subtotal()).toBeCloseTo(29.2);
});

test("actualizar cantidad a cero retira el producto y la nota vacía se omite del pedido", () => {
  const { agregarItem, actualizarCantidad, actualizarNota, itemsParaPedido, subtotal } = useCarritoStore.getState();
  agregarItem(puca, 1);
  agregarItem(chicha, 1);
  actualizarNota(puca.id, "Sin picante");
  actualizarCantidad(puca.id, 3);
  expect(itemsParaPedido()).toEqual([
    { producto_id: 14, cantidad: 3, nota: "Sin picante" },
    { producto_id: 20, cantidad: 1 },
  ]);

  actualizarCantidad(puca.id, 0);
  expect(itemsParaPedido()).toEqual([{ producto_id: 20, cantidad: 1 }]);
  expect(subtotal()).toBeCloseTo(4.2);
});

test("elegir la misma sede conserva el carrito y cambiar de sede lo limpia", () => {
  const { agregarItem, sincronizarSede } = useCarritoStore.getState();
  agregarItem(puca, 1);

  expect(sincronizarSede(1)).toBe(false);
  expect(useCarritoStore.getState().items).toHaveLength(1);
  expect(sincronizarSede(2)).toBe(true);
  expect(useCarritoStore.getState()).toMatchObject({ sedeId: 2, items: [] });
  expect(sincronizarSede(3)).toBe(false);
});

test("repetir pedido reemplaza la sede y usa el precio actualizado", () => {
  const { agregarItem, reemplazarCarrito, subtotal, itemsParaPedido } = useCarritoStore.getState();
  agregarItem(chicha, 1);
  reemplazarCarrito(2, [{ producto_id: 14, nombre: puca.nombre, precio_actual: "13.50", cantidad: 2 }]);

  expect(useCarritoStore.getState().sedeId).toBe(2);
  expect(subtotal()).toBe(27);
  expect(itemsParaPedido()).toEqual([{ producto_id: 14, cantidad: 2 }]);
});

test("el carrito de takeaway mantiene su propio total y envía platillo_id", () => {
  const { agregarItem, actualizarCantidad, totalPrecio, totalItems, getItemsParaPedido } = useCartStore.getState();
  agregarItem(puca);
  agregarItem(puca);
  agregarItem(chicha);
  expect(totalPrecio()).toBeCloseTo(29.2);
  expect(totalItems()).toBe(3);
  actualizarCantidad(chicha.id, 0);
  expect(getItemsParaPedido()).toEqual([{ platillo_id: 14, cantidad: 2 }]);
  expect(totalPrecio()).toBe(25);
});
