import { useEffect, useRef } from "react";
import { io } from "socket.io-client";
import { useAuthStore } from "@/store/authStore";

const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(/\/api\/?$/, "");

/**
 * Avisos en vivo de una reserva (RF-NOT-04).
 * Invitado: se autentica con el código y el token de su reserva y se une a su sala.
 * Cliente con sesión: se une a su sala privada de usuario. Sin ninguna de las dos, no conecta.
 * `onCambio` recibe el aviso (`evento`: creada, cancelada o asistio); la pantalla vuelve a consultar.
 */
export function useReservaEnVivo({ codigo, reservaId, token, activo, onCambio }) {
  const alCambiar = useRef(onCambio);
  alCambiar.current = onCambio;
  const esCliente = useAuthStore((estado) => estado.isAuthenticated && estado.usuario?.rol === "CLIENTE");

  useEffect(() => {
    if (!activo || !reservaId) return undefined;
    const comoInvitado = Boolean(token);
    if (!comoInvitado && !esCliente) return undefined;

    const socket = io(SOCKET_URL, {
      auth: (callback) =>
        callback(
          comoInvitado
            ? { reserva_codigo: codigo, reserva_token: token }
            : { token: useAuthStore.getState().accessToken }
        ),
      transports: ["websocket", "polling"],
    });
    socket.on("connect", () => {
      if (comoInvitado) socket.emit("seguir_reserva", { reserva_id: reservaId });
      else socket.emit("unirse_mi_cuenta", {});
    });
    socket.on("reserva_actualizada", (aviso) => {
      if (aviso?.reserva_id === reservaId) alCambiar.current?.(aviso);
    });
    return () => socket.disconnect();
  }, [activo, codigo, reservaId, token, esCliente]);
}
