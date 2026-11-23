import { useRef, useState } from "react";
import { LocateFixed } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { cn } from "@/lib/utils";

const URL_NOMINATIM = "https://nominatim.openstreetmap.org/reverse";
// Correo de contacto opcional que pide la política de uso de Nominatim (el navegador no permite fijar el User-Agent).
// Se define en frontend/.env como VITE_NOMINATIM_EMAIL; si falta, solo viaja el Referer del sitio.
const CONTACTO_NOMINATIM = import.meta.env.VITE_NOMINATIM_EMAIL || "";
const ESPERA_NOMINATIM_MS = 10000;
const MAX_DIRECCION = 250;

const MENSAJES = {
  DENEGADO: "No diste permiso para usar tu ubicación. Escribe tu dirección a mano.",
  NO_DISPONIBLE: "No pudimos obtener tu ubicación en este dispositivo. Escribe tu dirección a mano.",
  TIEMPO: "Tu ubicación tardó demasiado en responder. Inténtalo de nuevo o escribe tu dirección a mano.",
  SIN_CONEXION: "Sin conexión a internet. Revísala e inténtalo de nuevo, o escribe tu dirección a mano.",
  SERVICIO: "El servicio de direcciones no respondió. Inténtalo en un momento o escribe tu dirección a mano.",
  SIN_DIRECCION: "No encontramos una dirección para tu ubicación. Escribe tu dirección a mano.",
};

/** Arma una dirección corta (calle, número, zona, ciudad) a partir de la respuesta de Nominatim; si no hay detalle, usa `display_name`. */
export function direccionDesdeNominatim(datos) {
  const a = datos?.address || {};
  const calle = [a.road || a.pedestrian || a.footway, a.house_number].filter(Boolean).join(" ");
  const partes = [calle, a.neighbourhood || a.suburb || a.quarter, a.city || a.town || a.village || a.municipality, a.state].filter(Boolean);
  const texto = partes.length >= 2 ? partes.join(", ") : datos?.display_name || "";
  return texto.slice(0, MAX_DIRECCION);
}

function posicionActual() {
  return new Promise((resolver, rechazar) => {
    if (!navigator.geolocation) return rechazar({ codigo: "NO_DISPONIBLE" });
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => resolver(coords),
      (err) => rechazar({ codigo: err.code === 1 ? "DENEGADO" : err.code === 3 ? "TIEMPO" : "NO_DISPONIBLE" }),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 }
    );
  });
}

/** Un único request de reverse geocoding. No guarda ni reenvía las coordenadas a ningún otro servicio. */
async function direccionDeCoordenadas({ latitude, longitude }) {
  if (navigator.onLine === false) throw { codigo: "SIN_CONEXION" };
  const params = new URLSearchParams({
    format: "jsonv2",
    lat: String(latitude),
    lon: String(longitude),
    "accept-language": "es",
    addressdetails: "1",
    zoom: "18",
  });
  if (CONTACTO_NOMINATIM) params.set("email", CONTACTO_NOMINATIM);
  const control = new AbortController();
  const temporizador = window.setTimeout(() => control.abort(), ESPERA_NOMINATIM_MS);
  try {
    const respuesta = await fetch(`${URL_NOMINATIM}?${params}`, { headers: { Accept: "application/json" }, signal: control.signal });
    if (!respuesta.ok) throw { codigo: "SERVICIO" };
    const direccion = direccionDesdeNominatim(await respuesta.json());
    if (!direccion) throw { codigo: "SIN_DIRECCION" };
    return direccion;
  } catch (err) {
    if (err?.codigo) throw err;
    throw { codigo: navigator.onLine === false || err?.name !== "AbortError" ? "SIN_CONEXION" : "SERVICIO" };
  } finally {
    window.clearTimeout(temporizador);
  }
}

/**
 * «Usar mi ubicación actual»: pide permiso al navegador, convierte las coordenadas en una dirección con Nominatim
 * (OpenStreetMap) y se la entrega a `onDireccion` para que la persona la revise y la edite. Un solo request por clic,
 * sin autocompletar. El modelo de pedidos no tiene latitud/longitud, así que las coordenadas no se conservan.
 */
export function BotonUbicacion({ onDireccion }) {
  const [estado, setEstado] = useState({ fase: "reposo", mensaje: "" });
  const enCurso = useRef(false);

  const usar = async () => {
    if (enCurso.current) return;
    enCurso.current = true;
    setEstado({ fase: "cargando", mensaje: "Obteniendo tu ubicación…" });
    try {
      const coords = await posicionActual();
      setEstado({ fase: "cargando", mensaje: "Buscando tu dirección…" });
      onDireccion(await direccionDeCoordenadas(coords));
      setEstado({ fase: "exito", mensaje: "Dirección aproximada: revísala antes de continuar." });
    } catch (err) {
      setEstado({ fase: "error", mensaje: MENSAJES[err?.codigo] || MENSAJES.SERVICIO });
    } finally {
      enCurso.current = false;
    }
  };

  return (
    <div className="space-y-2" data-ubicacion>
      <Button
        type="button"
        variant="outline"
        className="min-h-12 w-full border-2 border-brand-accent text-base font-bold text-brand-brick sm:w-auto"
        onClick={usar}
        disabled={estado.fase === "cargando"}
      >
        {estado.fase === "cargando" ? <Spinner size="sm" /> : <LocateFixed className="h-5 w-5" aria-hidden="true" />}
        Usar mi ubicación actual
      </Button>
      <p
        role="status"
        aria-live="polite"
        className={cn("text-sm font-medium", estado.fase === "error" ? "text-brand-error" : "text-brand-muted")}
      >
        {estado.mensaje}
      </p>
    </div>
  );
}
