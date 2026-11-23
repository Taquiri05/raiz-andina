import { useCallback, useEffect, useRef, useState } from "react";
import { io } from "socket.io-client";
import { cocinaService } from "@/services/cocinaService";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";

/** El backend sirve Socket.IO en la raíz, no bajo /api (ver app/extensions.py). */
const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(
  /\/api\/?$/,
  ""
);

/** Refresca el tiempo transcurrido mostrado en las tarjetas sin volver a pedirlo al backend. */
const INTERVALO_TICK_MS = 15_000;

function normalizarPedido(datos, capturadoEn) {
  return {
    id: datos.id ?? datos.pedido_id,
    codigo: datos.codigo,
    estado: datos.estado,
    modalidad: datos.modalidad,
    mesaNumero: datos.mesa_numero ?? null,
    clienteNombreCorto: datos.cliente_nombre_corto ?? null,
    items: datos.items || [],
    minutosBase: datos.tiempo_transcurrido_min ?? 0,
    // Minutos desde el último cambio de estado (en «Listo»: desde que pasó a Listo).
    minutosEstadoBase: datos.minutos_en_estado ?? 0,
    estadoCapturadoEn: capturadoEn,
    capturadoEn,
  };
}

/**
 * Tablero de cocina en tiempo real (RF-KDS-01 a 05, HU-31/32). Carga la
 * cola inicial por HTTP y luego se mantiene sincronizada por Socket.IO
 * (room `kds_sede_<id>`, eventos `nuevo_pedido`/`pedido_actualizado`), con
 * resincronización automática si la conexión se corta (HU-34 CA3).
 */
export function useTableroCocina() {
  const usuario = useAuthStore((s) => s.usuario);
  const sedeId = usuario?.sede_id;

  const [pedidos, setPedidos] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [conectado, setConectado] = useState(false);
  const [ahora, setAhora] = useState(() => Date.now());

  const socketRef = useRef(null);

  const upsertPedido = useCallback((datos) => {
    setPedidos((prev) => {
      const idx = prev.findIndex((p) => p.id === datos.id);
      if (idx === -1) return [...prev, datos];
      const copia = [...prev];
      copia[idx] = { ...copia[idx], ...datos };
      return copia;
    });
  }, []);

  const sincronizar = useCallback(() => {
    const capturadoEn = Date.now();
    return cocinaService
      .listarPedidos()
      .then((data) => {
        setPedidos(data.map((p) => normalizarPedido(p, capturadoEn)));
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, []);

  useEffect(() => {
    if (!sedeId) return undefined;

    let activo = true;
    setCargando(true);
    sincronizar().finally(() => activo && setCargando(false));

    const socket = io(SOCKET_URL, {
      // Se evalúa en cada handshake, también después de renovar el JWT antes
      // de una reconexión automática.
      auth: (callback) => callback({ token: useAuthStore.getState().accessToken }),
      transports: ["websocket", "polling"],
    });
    socketRef.current = socket;
    let primeraConexion = true;

    const unirseSala = () => {
      socket.emit("unirse_kds", { sede_id: sedeId });
    };

    // "connect" se dispara tanto en la conexión inicial como tras cada
    // reconexión automática — unirse a la room y resincronizar acá cubre
    // ambos casos sin lógica aparte para el reintento (HU-34 CA3). La
    // primera vez no hace falta resincronizar: el fetch de arriba ya trajo
    // el estado inicial.
    socket.on("connect", () => {
      setConectado(true);
      unirseSala();
      if (primeraConexion) {
        primeraConexion = false;
      } else if (activo) {
        sincronizar();
      }
    });
    socket.on("disconnect", () => setConectado(false));
    socket.on("connect_error", () => setConectado(false));

    socket.on("nuevo_pedido", (payload) => {
      upsertPedido(normalizarPedido(payload, Date.now()));
    });

    socket.on("pedido_actualizado", (payload) => {
      const id = payload.pedido_id;
      if (payload.estado === "ENTREGADO" || payload.estado === "CANCELADO") {
        setPedidos((prev) => prev.filter((p) => p.id !== id));
        return;
      }
      setPedidos((prev) => {
        const idx = prev.findIndex((p) => p.id === id);
        if (idx === -1) return prev;
        if (prev[idx].estado === payload.estado) return prev;
        const copia = [...prev];
        copia[idx] = { ...copia[idx], estado: payload.estado, minutosEstadoBase: 0, estadoCapturadoEn: Date.now() };
        return copia;
      });
    });

    return () => {
      activo = false;
      socket.emit("dejar_kds", { sede_id: sedeId });
      socket.disconnect();
      socketRef.current = null;
    };
  }, [sedeId, sincronizar, upsertPedido]);

  // Tick periódico solo para refrescar "hace N min" en pantalla — no vuelve
  // a pedir nada al backend (RF-KDS-02: "se vaya actualizando").
  useEffect(() => {
    const id = setInterval(() => setAhora(Date.now()), INTERVALO_TICK_MS);
    return () => clearInterval(id);
  }, []);

  const avanzarPedido = useCallback(async (pedido, siguienteEstado) => {
    try {
      const actualizado = await cocinaService.avanzarEstado(pedido.id, siguienteEstado);
      setPedidos((prev) =>
        prev.map((p) =>
          p.id === pedido.id && p.estado !== actualizado.estado
            ? { ...p, estado: actualizado.estado, minutosEstadoBase: 0, estadoCapturadoEn: Date.now() }
            : p
        )
      );
    } catch (err) {
      setError(getErrorMessage(err));
      // El estado real puede haber cambiado por otra vía (otro dispositivo,
      // condición de carrera) — resincronizar evita dejar la tarjeta en una
      // columna que ya no corresponde.
      sincronizar();
    }
  }, [sincronizar]);

  const pedidosConTiempo = pedidos.map((p) => ({
    ...p,
    minutosTranscurridos: p.minutosBase + Math.floor((ahora - p.capturadoEn) / 60000),
    minutosEnEstado: p.minutosEstadoBase + Math.floor((ahora - p.estadoCapturadoEn) / 60000),
  }));

  return { pedidos: pedidosConTiempo, cargando, error, conectado, avanzarPedido };
}
