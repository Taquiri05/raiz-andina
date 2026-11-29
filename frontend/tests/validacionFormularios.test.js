import { registroSchema, restablecerContrasenaSchema } from "@/schemas/authSchema";
import { construirCheckoutSchema } from "@/schemas/checkoutSchema";
import { reservaRegistradoSchema, reservaSchema } from "@/schemas/reservaSchema";
import { zodResolver } from "@/utils/zodResolver";

const invitado = {
  invitado_nombre: "Ana Torres",
  invitado_telefono: "987 654 321",
  invitado_email: "ana@example.invalid",
};
const reserva = { fecha: "2026-12-10", hora: "19:00", num_personas: "4", tipo_ocasion: "familiar" };

test("solo el delivery exige dirección, tanto para invitado como para cliente", () => {
  expect(construirCheckoutSchema(true).parse({ modalidad: "RECOJO" })).toEqual({ modalidad: "RECOJO" });
  expect(construirCheckoutSchema(false).safeParse({ modalidad: "RECOJO", ...invitado }).success).toBe(true);

  for (const [autenticado, datos] of [[true, {}], [false, invitado]]) {
    const resultado = construirCheckoutSchema(autenticado).safeParse({ modalidad: "DELIVERY", ...datos });
    expect(resultado.error.issues).toEqual(expect.arrayContaining([
      expect.objectContaining({ path: ["direccion_entrega"] }),
    ]));
  }
});

test("el checkout invitado normaliza el celular y rechaza datos de contacto inválidos", () => {
  const schema = construirCheckoutSchema(false);
  const payload = { modalidad: "DELIVERY", direccion_entrega: "Jr. Lima 123", ...invitado };
  expect(schema.parse(payload).invitado_telefono).toBe("987654321");
  const { error } = schema.safeParse({ ...payload, invitado_telefono: "123", invitado_email: "ana" });
  expect(error.issues.map(({ path }) => path[0])).toEqual(["invitado_telefono", "invitado_email"]);
});

test("la reserva con sesión toma el tamaño del grupo y la de invitado exige contacto", () => {
  expect(reservaRegistradoSchema.parse(reserva).num_personas).toBe(4);
  const { error } = reservaSchema.safeParse({
    ...reserva, cliente_nombre: "Ana", cliente_contacto: "123", num_personas: 31,
  });
  expect(error.issues.map(({ path }) => path[0])).toEqual(["cliente_contacto", "num_personas"]);
});

test("el registro acepta un teléfono vacío pero exige contraseña de ocho caracteres", () => {
  const datos = { nombre: "Ana", email: "ana@example.invalid", telefono: "" };
  expect(registroSchema.safeParse({ ...datos, password: "prueba-0" }).success).toBe(true);
  const { error } = registroSchema.safeParse({ ...datos, password: "prueba0" });
  expect(error.issues[0]).toMatchObject({ path: ["password"] });
});

test("el restablecimiento atribuye el error de contraseñas distintas a la confirmación", () => {
  const password = "prueba-0";
  expect(restablecerContrasenaSchema.safeParse({ password, confirmar: password }).success).toBe(true);
  const { error } = restablecerContrasenaSchema.safeParse({ password, confirmar: "prueba-1" });
  expect(error.issues[0]).toMatchObject({
    path: ["confirmar"],
    message: "Las contraseñas no coinciden",
  });
});


test("el resolver devuelve errores de Zod 4 por campo con sus mensajes en español", async () => {
  const validar = zodResolver(construirCheckoutSchema(false));
  const { errors, values } = await validar({ ...invitado, modalidad: "INCORRECTA", invitado_email: "ana" }, {}, { fields: {} });

  expect(values).toEqual({});
  expect(errors).toMatchObject({
    modalidad: { message: "Elige una modalidad de entrega" },
    invitado_email: { message: "Correo electrónico inválido" },
  });
});

test("el resolver entrega los datos normalizados cuando el formulario es válido", async () => {
  const validar = zodResolver(construirCheckoutSchema(false));
  const resultado = await validar({ ...invitado, modalidad: "RECOJO" }, {}, { fields: {} });

  expect(resultado).toEqual({
    errors: {},
    values: { ...invitado, modalidad: "RECOJO", invitado_telefono: "987654321" },
  });
});
