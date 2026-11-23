import { useEffect, useRef } from "react";
import { io } from "socket.io-client";
import { useAuthStore } from "@/store/authStore";

const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(/\/api\/?$/, "");

/**
 * Aviso en vivo de una entrada de lista de espera (HU-38, RF-NOT-04).
 * Invitado: se autentica con el id y el token de su entrada. Cliente con sesión: con su JWT.
 * En ambos casos el servidor decide si puede unirse a la sala de ESA entrada.
 * `onCambio` recibe el aviso o `{ evento: "reconexion" }` al reconectar, para volver a consultar (HU-34 CA3).
 */
export function useListaEsperaEnVivo({ id, token, activo, onCambio }) {
  const alCambiar = useRef(onCambio);
  alCambiar.current = onCambio;
  const esCliente = useAuthStore((estado) => estado.isAuthenticated && estado.usuario?.rol === "CLIENTE");

  useEffect(() => {
    if (!activo || !id) return undefined;
    const comoInvitado = Boolean(token);
    if (!comoInvitado && !esCliente) return undefined;

    let conectadoAntes = false;
    const socket = io(SOCKET_URL, {
      auth: (callback) =>
        callback(
          comoInvitado
            ? { lista_espera_id: Number(id), lista_espera_token: token }
            : { token: useAuthStore.getState().accessToken }
        ),
      transports: ["websocket", "polling"],
    });
    socket.on("connect", () => {
      socket.emit("seguir_lista_espera", { lista_espera_id: Number(id) });
      if (conectadoAntes) alCambiar.current?.({ evento: "reconexion" });
      conectadoAntes = true;
    });
    socket.on("lista_espera_actualizada", (aviso) => {
      if (aviso?.id === Number(id)) alCambiar.current?.(aviso);
    });
    return () => socket.disconnect();
  }, [activo, id, token, esCliente]);
}
