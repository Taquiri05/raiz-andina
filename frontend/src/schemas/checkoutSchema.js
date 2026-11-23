import { z } from "zod";
import { celularRequerido } from "./peruSchemas";

/**
 * Espeja las validaciones de POST /api/pedidos en el backend
 * (`PedidoCreateSchema` + `InvitadoSchema`, RF-PED-02/03, RF-AUT-06):
 * dirección obligatoria solo si la modalidad es DELIVERY (HU-19 CA1/CA2), y
 * datos de invitado obligatorios solo si no hay sesión iniciada.
 *
 * Se construye como función porque cuáles campos son obligatorios depende
 * de si el cliente está autenticado — eso no se sabe hasta render time.
 */
export function construirCheckoutSchema(autenticado) {
  return z
    .object({
      modalidad: z.enum(["DELIVERY", "RECOJO"], {
        errorMap: () => ({ message: "Elige una modalidad de entrega" }),
      }),
      direccion_entrega: z.string().max(250, "Máximo 250 caracteres").optional().or(z.literal("")),
      ...(autenticado
        ? {}
        : {
            invitado_nombre: z
              .string()
              .min(2, "El nombre debe tener al menos 2 caracteres")
              .max(100, "Máximo 100 caracteres"),
            invitado_telefono: celularRequerido(),
            invitado_email: z.string().email("Correo electrónico inválido"),
          }),
    })
    .superRefine((datos, ctx) => {
      if (datos.modalidad === "DELIVERY" && !datos.direccion_entrega) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["direccion_entrega"],
          message: "La dirección de entrega es obligatoria para delivery.",
        });
      }
    });
}
