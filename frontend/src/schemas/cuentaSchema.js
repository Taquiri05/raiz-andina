import { z } from "zod";
import { celularOpcional } from "./peruSchemas";

const nombre = z.string().trim().min(2, "Escribe el nombre completo (mínimo 2 caracteres).").max(100, "Máximo 100 caracteres.");
const email = z.string().trim().min(1, "Escribe el correo electrónico.").email("Escribe un correo válido, por ejemplo nombre@dominio.pe.");

/** Espeja `UsuarioCreateSchema` del backend (RF-AUT-08, HU-05): ADMIN_SEDE, COCINA y MOZO requieren sede_id (CA1, HU-57). */
export const cuentaSchema = z
  .object({
    nombre,
    email,
    telefono: celularOpcional(),
    password: z
      .string()
      .min(8, "La contraseña debe tener al menos 8 caracteres.")
      .max(128, "La contraseña admite hasta 128 caracteres."),
    rol: z.enum(["ADMIN_SEDE", "COCINA", "MOZO"], { errorMap: () => ({ message: "Elige un rol." }) }),
    sede_id: z.coerce.number({ invalid_type_error: "Elige una sede." }).int().positive("Elige una sede."),
  })
  .required();

/** Edición: solo nombre, correo y teléfono. El rol y la sede no se cambian aquí (la sede tiene su propio paso). */
export const cuentaEdicionSchema = z.object({ nombre, email, telefono: celularOpcional() });
