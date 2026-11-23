import { z } from "zod";
import {
  MENSAJE_CELULAR,
  MENSAJE_DNI,
  MENSAJE_RUC,
  MENSAJE_TELEFONO_SEDE,
  normalizarCelular,
  normalizarDni,
  normalizarRuc,
  normalizarTelefonoSede,
} from "@/utils/peru";

function campo(normalizar, mensaje, { opcional }) {
  const base = z
    .string({ required_error: mensaje, invalid_type_error: mensaje })
    .trim()
    .superRefine((valor, ctx) => {
      if (opcional && valor === "") return;
      if (normalizar(valor) === null) ctx.addIssue({ code: z.ZodIssueCode.custom, message: mensaje });
    })
    .transform((valor) => (valor === "" ? "" : normalizar(valor)));
  return opcional ? base.optional() : base;
}

/** Celular peruano obligatorio: valida 9 dígitos con 9 inicial y entrega el valor normalizado. */
export const celularRequerido = () => campo(normalizarCelular, MENSAJE_CELULAR, { opcional: false });
/** Igual, pero acepta vacío (el formulario lo descarta antes de enviarlo). */
export const celularOpcional = () => campo(normalizarCelular, MENSAJE_CELULAR, { opcional: true });
/** Teléfono de una sede: celular o fijo con código de ciudad; vacío permitido. */
export const telefonoSedeOpcional = () => campo(normalizarTelefonoSede, MENSAJE_TELEFONO_SEDE, { opcional: true });
export const dniRequerido = () => campo(normalizarDni, MENSAJE_DNI, { opcional: false });
export const rucRequerido = () => campo(normalizarRuc, MENSAJE_RUC, { opcional: false });
