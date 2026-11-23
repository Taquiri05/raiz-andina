import { z } from "zod";
import { telefonoSedeOpcional } from "./peruSchemas";

/** Espeja `SedeCreateSchema`/`SedeUpdateSchema` del backend (RF-ADM-01). */
export const sedeSchema = z.object({
  nombre: z.string().min(2, "Mínimo 2 caracteres").max(80, "Máximo 80 caracteres"),
  direccion: z.string().min(2, "Mínimo 2 caracteres").max(200, "Máximo 200 caracteres"),
  telefono: telefonoSedeOpcional(),
  hora_apertura: z.string().min(1, "Obligatorio"),
  hora_cierre: z.string().min(1, "Obligatorio"),
});
