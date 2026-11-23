import { z } from "zod";
import { celularOpcional } from "./peruSchemas";

export const loginSchema = z.object({
  email: z.string().email("Correo electrónico inválido"),
  password: z.string().min(1, "La contraseña es obligatoria"),
});

// Espeja RegistroClienteSchema del backend (nombre, email, telefono?,
// password >= 8 — HU-01 CA3). telefono acepta "" para que un campo vacío de
// react-hook-form no falle la validación; se descarta antes de enviarlo.
export const registroSchema = z.object({
  nombre: z
    .string()
    .min(2, "El nombre debe tener al menos 2 caracteres")
    .max(100, "Máximo 100 caracteres"),
  email: z.string().email("Correo electrónico inválido"),
  telefono: celularOpcional(),
  password: z
    .string()
    .min(8, "La contraseña debe tener al menos 8 caracteres")
    .max(128, "Máximo 128 caracteres"),
});

export const olvideContrasenaSchema = z.object({
  email: z.string().email("Correo electrónico inválido"),
});

// Espeja RestablecerPasswordSchema del backend (nueva_contraseña >= 8) más la
// confirmación, que solo se valida acá y no viaja al servidor.
export const restablecerContrasenaSchema = z
  .object({
    password: z
      .string()
      .min(8, "La contraseña debe tener al menos 8 caracteres")
      .max(128, "Máximo 128 caracteres"),
    confirmar: z.string().min(1, "Confirma tu contraseña"),
  })
  .refine((d) => d.password === d.confirmar, {
    message: "Las contraseñas no coinciden",
    path: ["confirmar"],
  });
