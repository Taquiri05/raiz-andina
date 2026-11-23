import { z } from "zod";
import { celularOpcional, celularRequerido } from "./peruSchemas";

const comunes = {
  fecha: z.string().min(1, "Elige una fecha"),
  hora: z.string().min(1, "Elige una hora"),
  num_personas: z.coerce.number().min(1, "Mínimo 1 persona").max(30, "Máximo 30 personas"),
  tipo_ocasion: z.enum(["familiar", "romantica", "reunion"], {
    errorMap: () => ({ message: "Selecciona un tipo de ocasión" }),
  }),
};

/** Invitado: nombre y teléfono obligatorios. */
export const reservaSchema = z.object({
  cliente_nombre: z.string().min(2, "Mínimo 2 caracteres").max(100),
  cliente_contacto: celularRequerido(),
  ...comunes,
});

/** Cliente con sesión: nombre y teléfono son opcionales (el servidor usa los de su cuenta). */
export const reservaRegistradoSchema = z.object({
  cliente_nombre: z.union([z.literal(""), z.string().min(2, "Mínimo 2 caracteres").max(100)]).optional(),
  cliente_contacto: celularOpcional(),
  ...comunes,
});
