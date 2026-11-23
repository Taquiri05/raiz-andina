import { z } from "zod";

/**
 * Espeja `PlatilloCreateSchema`/`PlatilloUpdateSchema` del backend
 * (RF-MEN-03): mismo mínimo/máximo de caracteres y precio > 0. `sede_id` no
 * es un campo del formulario — lo decide el panel (la del ADMIN_SEDE, o la
 * elegida por el SUPER_ADMIN), no algo que el producto en sí deba escoger.
 */
export const productoSchema = z.object({
  nombre: z.string().min(2, "Mínimo 2 caracteres").max(150, "Máximo 150 caracteres"),
  descripcion: z.string().max(2000, "Máximo 2000 caracteres").optional().or(z.literal("")),
  precio: z.coerce
    .number({ invalid_type_error: "Ingresa un precio válido" })
    .positive("El precio debe ser mayor a 0"),
  categoria_id: z.coerce
    .number({ invalid_type_error: "Elige una categoría" })
    .int()
    .positive("Elige una categoría"),
});

/** Mismos límites que `cloudinary_service._validar_archivo` — se valida acá
 * antes de subir para no gastar el POST si ya se sabe que va a fallar. */
export const TIPOS_IMAGEN_PERMITIDOS = ["image/jpeg", "image/png", "image/webp"];
export const TAMANO_IMAGEN_MAXIMO_BYTES = 5 * 1024 * 1024;

export function validarImagenProducto(archivo) {
  if (!TIPOS_IMAGEN_PERMITIDOS.includes(archivo.type)) {
    return "Formato de imagen no válido. Usa JPG, PNG o WebP.";
  }
  if (archivo.size > TAMANO_IMAGEN_MAXIMO_BYTES) {
    return "La imagen supera el tamaño máximo de 5MB.";
  }
  return null;
}
