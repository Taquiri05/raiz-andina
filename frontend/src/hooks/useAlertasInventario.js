import { useEffect, useState } from "react";
import { io } from "socket.io-client";
import { useAuthStore } from "@/store/authStore";

const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(/\/api\/?$/, "");

/** Alertas operativas confirmadas: nunca sustituyen la carga inicial por HTTP. */
export function useAlertasInventario(sedeId) {
  const [alerta, setAlerta] = useState(null);

  useEffect(() => {
    if (!sedeId) return undefined;
    const socket = io(SOCKET_URL, {
      auth: (callback) => callback({ token: useAuthStore.getState().accessToken }),
      transports: ["websocket", "polling"],
    });
    const unirse = () => socket.emit("unirse_alertas_inventario", { sede_id: sedeId });
    socket.on("connect", unirse);
    socket.on("alerta_inventario", (datos) => setAlerta(datos));
    return () => socket.disconnect();
  }, [sedeId]);

  return { alerta, limpiarAlerta: () => setAlerta(null) };
}
