import { useCallback, useEffect, useRef, useState } from "react";
import { io } from "socket.io-client";
import { salonService } from "@/services/salonService";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";

const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(/\/api\/?$/, "");
const ESPERA_REFRESCO_MS = 250;

/**
 * Salón en tiempo real (RF-MES-01, RF-NOT-07). La carga inicial va por HTTP;
 * Socket.IO (sala del salón de la sede) solo avisa que algo cambió y se vuelve
 * a pedir el estado real, así una reconexión nunca deja datos viejos.
 * `avisos` guarda los pedidos que cocina marcó Listo hasta que se descartan.
 */
export function useSalon(sedeId) {
  const [mesas, setMesas] = useState([]);
  const [cuentas, setCuentas] = useState([]);
  const [cargando, setCargando] = useState(Boolean(sedeId));
  const [error, setError] = useState("");
  const [conectado, setConectado] = useState(false);
  const [avisos, setAvisos] = useState([]);
  const temporizador = useRef(null);
  const montado = useRef(true);

  const recargar = useCallback(async () => {
    if (!sedeId) return;
    try {
      const [listaMesas, listaCuentas] = await Promise.all([
        salonService.listarMesas(),
        salonService.listarCuentas("ABIERTA"),
      ]);
      if (!montado.current) return;
      setMesas(listaMesas);
      setCuentas(listaCuentas);
      setError("");
    } catch (err) {
      if (montado.current) setError(getErrorMessage(err));
    } finally {
      if (montado.current) setCargando(false);
    }
  }, [sedeId]);

  const recargarPronto = useCallback(() => {
    window.clearTimeout(temporizador.current);
    temporizador.current = window.setTimeout(recargar, ESPERA_REFRESCO_MS);
  }, [recargar]);

  useEffect(() => {
    montado.current = true;
    if (!sedeId) return undefined;
    setCargando(true);
    recargar();

    const socket = io(SOCKET_URL, {
      auth: (callback) => callback({ token: useAuthStore.getState().accessToken }),
      transports: ["websocket", "polling"],
    });
    let primeraConexion = true;
    socket.on("connect", () => {
      setConectado(true);
      socket.emit("unirse_salon", { sede_id: sedeId });
      if (!primeraConexion) recargar();
      primeraConexion = false;
    });
    socket.on("disconnect", () => setConectado(false));
    socket.on("connect_error", () => setConectado(false));
    ["mesa_estado", "cuenta_actualizada", "pedido_mesa_actualizado"].forEach((evento) =>
      socket.on(evento, recargarPronto)
    );
    socket.on("pedido_listo", (datos) => {
      setAvisos((actuales) =>
        actuales.some((a) => a.pedido_id === datos.pedido_id) ? actuales : [...actuales, datos]
      );
      recargarPronto();
    });

    return () => {
      montado.current = false;
      window.clearTimeout(temporizador.current);
      socket.disconnect();
    };
  }, [sedeId, recargar, recargarPronto]);

  return {
    mesas,
    cuentas,
    cargando,
    error,
    conectado,
    avisos,
    descartarAviso: (pedidoId) => setAvisos((a) => a.filter((x) => x.pedido_id !== pedidoId)),
    recargar,
  };
}
