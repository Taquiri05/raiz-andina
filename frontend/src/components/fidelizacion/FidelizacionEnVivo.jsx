import { useEffect } from "react";
import { io } from "socket.io-client";
import { Trophy, X } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { useFidelizacionStore } from "@/store/fidelizacionStore";

const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(/\/api\/?$/, "");
const ETIQUETA = { BRONCE: "Bronce", PLATA: "Plata", ORO: "Oro" };

/**
 * Escucha la sala privada del cliente (`usuario_{id}`) y avisa de forma
 * accesible cuando sube de nivel (HU-41 CA3). Se monta una sola vez en la app;
 * "Mi cuenta" solo lee el store, así hay un único socket por pestaña.
 */
export function FidelizacionEnVivo() {
  const { isAuthenticated, usuario } = useAuthStore();
  const { aviso, registrarCambio, avisarNivel, descartarAviso } = useFidelizacionStore();
  const esCliente = isAuthenticated && usuario?.rol === "CLIENTE";

  useEffect(() => {
    if (!esCliente) return undefined;
    const socket = io(SOCKET_URL, {
      auth: (callback) => callback({ token: useAuthStore.getState().accessToken }),
      transports: ["websocket", "polling"],
    });
    socket.on("connect", () => socket.emit("unirse_mi_cuenta", {}));
    socket.on("puntos_actualizados", registrarCambio);
    socket.on("nivel_cambiado", (datos) => {
      avisarNivel({
        nivel: datos.nivel,
        sube: datos.sube,
        texto: datos.sube
          ? `¡Felicidades! Subiste a nivel ${ETIQUETA[datos.nivel] || datos.nivel}.`
          : `Tu nivel ahora es ${ETIQUETA[datos.nivel] || datos.nivel}.`,
      });
    });
    return () => socket.disconnect();
  }, [esCliente, registrarCambio, avisarNivel]);

  if (!esCliente || !aviso) return null;
  return (
    <div className="fixed inset-x-0 bottom-4 z-40 flex justify-center px-4" data-aviso-nivel>
      <div
        role="status"
        aria-live="polite"
        className="flex w-full max-w-md items-start gap-3 rounded-xl border border-brand-line bg-brand-surface p-4 shadow-elevated"
      >
        <Trophy className="mt-0.5 h-5 w-5 shrink-0 text-brand-orange" aria-hidden="true" />
        <p className="flex-1 text-sm font-medium text-brand-brick">{aviso.texto}</p>
        <button
          type="button"
          onClick={descartarAviso}
          aria-label="Cerrar aviso de nivel"
          className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-brand-muted hover:bg-brand-cream focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
