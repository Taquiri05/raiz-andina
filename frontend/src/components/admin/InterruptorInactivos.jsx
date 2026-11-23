import { Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { etiquetaInterruptor } from "@/utils/inactivos";

/**
 * Interruptor «Ver inactivos (N)» / «Ver inactivas (N)». No se dibuja si no hay nada inactivo.
 * `genero`: "m" (cupones) o "f" (sedes).
 */
export function InterruptorInactivos({ genero = "m", inactivos, activo, onCambiar }) {
  if (!inactivos) return null;
  const Icono = activo ? EyeOff : Eye;
  return (
    <Button
      type="button"
      size="sm"
      variant={activo ? "default" : "outline"}
      aria-pressed={activo}
      onClick={() => onCambiar(!activo)}
      data-interruptor-inactivos
      className="text-base"
    >
      <Icono className="h-4 w-4" aria-hidden="true" /> {etiquetaInterruptor(genero, inactivos)}
    </Button>
  );
}
