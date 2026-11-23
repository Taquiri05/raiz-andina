import { useCallback, useEffect, useRef, useState } from "react";
import { io } from "socket.io-client";
import { adminService } from "@/services/adminService";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";

const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(/\/api\/?$/, "");

const TAMANO_PAGINA = 20;

const clave = (alerta) => `${alerta.pedido_id}:${alerta.estado}`;

/** Une la lista del día con las alertas en vivo sin duplicar pedido+estado. */
function fusionar(actuales, nueva) {
  if (actuales.some((alerta) => clave(alerta) === clave(nueva))) return actuales;
  return [nueva, ...actuales];
}

/**
 * Alertas de pedido demorado de la sede (HU-25, HU-35). La lista del día sale
 * de HTTP (sobrevive a recargas y reconexiones); Socket.IO solo agrega las
 * nuevas en tiempo real. `nueva` guarda la última recibida en vivo para
 * avisar al administrador, hasta que la descarte. La lista va paginada
 * (`pagina`, `irAPagina`); `total` es el conteo real del día, no el de la página.
 */
export function usePedidosDemorados(sedeId) {
  const [alertas, setAlertas] = useState([]);
  const [pagina, setPagina] = useState(1);
  const [total, setTotal] = useState(0);
  const [paginas, setPaginas] = useState(1);
  const [cargando, setCargando] = useState(Boolean(sedeId));
  const [error, setError] = useState("");
  const [nueva, setNueva] = useState(null);
  const [porDevolver, setPorDevolver] = useState(null); // V18: último pago por devolver recibido en vivo
  const cargaId = useRef(0);
  const paginaRef = useRef(1);
  const alertasRef = useRef([]);
  alertasRef.current = alertas;

  const recargar = useCallback(async () => {
    if (!sedeId) return;
    const id = ++cargaId.current;
    setCargando(true);
    setError("");
    try {
      const datos = await adminService.listarAlertasDemora(sedeId, { page: paginaRef.current, page_size: TAMANO_PAGINA });
      if (id === cargaId.current) {
        const items = datos.items ?? datos.alertas ?? [];
        setAlertas(items);
        setTotal(datos.total ?? items.length);
        setPaginas(datos.pages ?? 1);
      }
    } catch (err) {
      if (id === cargaId.current) setError(getErrorMessage(err));
    } finally {
      if (id === cargaId.current) setCargando(false);
    }
  }, [sedeId]);

  const irAPagina = useCallback((numero) => {
    paginaRef.current = numero;
    setPagina(numero);
    recargar();
  }, [recargar]);

  useEffect(() => {
    paginaRef.current = 1;
    setPagina(1);
    setTotal(0);
    setPaginas(1);
    setAlertas([]);
    setNueva(null);
    setPorDevolver(null);
    if (!sedeId) {
      setCargando(false);
      return undefined;
    }
    recargar();
    const socket = io(SOCKET_URL, {
      auth: (callback) => callback({ token: useAuthStore.getState().accessToken }),
      transports: ["websocket", "polling"],
    });
    let primeraConexion = true;
    socket.on("connect", () => {
      socket.emit("unirse_alertas_operativas", { sede_id: sedeId });
      // Tras una reconexión se pudo perder alguna alerta: se pide la lista real.
      if (!primeraConexion) recargar();
      primeraConexion = false;
    });
    socket.on("pago_por_devolver", (datos) => {
      if (Number(datos?.sede_id) !== Number(sedeId)) return;
      setPorDevolver(datos);
    });
    socket.on("pedido_demorado", (datos) => {
      if (Number(datos?.sede_id) !== Number(sedeId)) return;
      // El total cuenta cada alerta nueva una sola vez; la lista visible solo la
      // recibe en la primera página, que es donde caen las más recientes.
      if (!alertasRef.current.some((alerta) => clave(alerta) === clave(datos))) {
        setTotal((cantidad) => cantidad + 1);
        if (paginaRef.current === 1) setAlertas((actuales) => fusionar(actuales, datos).slice(0, TAMANO_PAGINA));
      }
      setNueva(datos);
    });
    return () => socket.disconnect();
  }, [sedeId, recargar]);

  return {
    alertas, total, pagina, paginas, irAPagina, cargando, error, nueva, descartarNueva: () => setNueva(null), recargar,
    porDevolver, descartarPorDevolver: () => setPorDevolver(null),
  };
}
