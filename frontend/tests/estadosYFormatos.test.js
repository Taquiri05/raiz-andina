import { COLUMNAS_KDS, ESTADOS_PEDIDO, ESTADOS_PEDIDO_CLIENTE, PASOS_SEGUIMIENTO_PEDIDO, TRANSICIONES_PEDIDO } from "@/utils/constants";
import { formatearDateTime, formatearHora, formatearPrecio } from "@/utils/formatters";

test("takeaway puede cancelarse al recibirlo y sus estados terminales no tienen salida", () => {
  expect(TRANSICIONES_PEDIDO.recibido).toEqual(["en_preparacion", "cancelado"]);
  expect(TRANSICIONES_PEDIDO.en_preparacion).toEqual(["listo"]);
  expect(TRANSICIONES_PEDIDO.listo).toEqual(["entregado"]);
  expect(TRANSICIONES_PEDIDO).not.toHaveProperty("entregado");
  expect(TRANSICIONES_PEDIDO).not.toHaveProperty("cancelado");
  expect(ESTADOS_PEDIDO.cancelado.label).toBe("Cancelado");
});

test("cocina avanza hasta Listo y el cliente también distingue Entregado y Cancelado", () => {
  expect(COLUMNAS_KDS.map(({ estado, siguiente }) => [estado, siguiente])).toEqual([
    ["RECIBIDO", "EN_PREPARACION"], ["EN_PREPARACION", "LISTO"], ["LISTO", null],
  ]);
  expect(PASOS_SEGUIMIENTO_PEDIDO).toEqual(["RECIBIDO", "EN_PREPARACION", "LISTO", "ENTREGADO"]);
  expect(ESTADOS_PEDIDO_CLIENTE.CANCELADO.label).toBe("Cancelado");
});

test("formatea el precio en soles y conserva dos decimales o cero por defecto", () => {
  expect(formatearPrecio("12.5")).toMatch(/^S\/\s*12\.50$/);
  expect(formatearPrecio(null)).toMatch(/^S\/\s*0\.00$/);
});

test("convierte un instante UTC a Lima cuando el día local es el anterior", () => {
  expect(formatearDateTime("2026-12-10T03:05:00Z")).toBe("09/12/2026, 10:05 p. m.");
  expect(formatearDateTime("2026-12-10T03:05:00")).toBe("10/12/2026, 3:05 a. m.");
  expect(formatearHora("00:00")).toBe("12:00 a. m.");
  expect(formatearHora("12:00:00")).toBe("12:00 p. m.");
});
