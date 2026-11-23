import { MapPin, Clock } from "lucide-react";
import { formatearHorario12 } from "@/utils/fechaHora";

/**
 * Placa con el nombre, la dirección y el horario de la sede, abajo a la izquierda de la cabecera. Es oscura y
 * semitransparente con esquinas redondeadas, así el texto cumple contraste AA sin importar la foto de portada.
 * La usan la cabecera real de la carta y la vista previa del panel, para que ambas tengan la misma composición.
 */
export function PlacaSede({ sede, Titulo = "p", compacta = false, grande = false }) {
  if (!sede) return null;
  return (
    <div
      className={`absolute bottom-3 left-3 right-3 rounded-2xl bg-brand-ink/80 text-brand-cream shadow-elevated backdrop-blur-sm sm:left-8 sm:right-auto ${
        grande ? "max-w-2xl sm:bottom-8 sm:px-8 sm:py-6" : "max-w-xl sm:bottom-6"
      } ${compacta ? "p-3 sm:px-5 sm:py-4" : grande ? "p-4" : "p-4 sm:px-6 sm:py-5"}`}
      data-placa-sede
    >
      <Titulo className={`font-display font-extrabold leading-tight tracking-tight ${compacta ? "text-2xl sm:text-3xl" : grande ? "text-4xl sm:text-6xl" : "text-3xl sm:text-5xl"}`}>
        {sede.nombre}
      </Titulo>
      <div className={`mt-2 flex flex-col gap-1 text-brand-cream sm:flex-row sm:flex-wrap sm:gap-x-5 ${grande ? "text-base sm:text-lg" : "text-sm"}`}>
        <span className="flex items-center gap-1.5">
          <MapPin className="h-4 w-4 shrink-0" aria-hidden="true" />
          {sede.direccion}
        </span>
        <span className="flex items-center gap-1.5">
          <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
          {formatearHorario12(sede.hora_apertura, sede.hora_cierre)}
        </span>
      </div>
    </div>
  );
}
