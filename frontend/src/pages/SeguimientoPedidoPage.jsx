import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { io } from "socket.io-client";
import { Package, Radio, WifiOff } from "lucide-react";
import { pagoService } from "@/services/pagoService";
import { CancelarPedido } from "@/components/pedidos/CancelarPedido";
import {
  eliminarTokenSeguimiento,
  obtenerTokenSeguimiento,
} from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import {
  ESTADOS_PEDIDO_CLIENTE,
  PASOS_SEGUIMIENTO_PEDIDO,
  ESTADOS_PAGO,
  MODALIDAD_LABELS,
} from "@/utils/constants";
import { formatearPrecio } from "@/utils/formatters";
import { desglosePedido } from "@/utils/desglosePedido";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { LoadingPage, Alert } from "@/components/ui/Spinner";

// V18: qué ve el cliente de un pedido cancelado con pago en línea (el backend lo resume en `devolucion`).
const AVISOS_DEVOLUCION = {
  EN_CURSO: "Tu pedido venció, pero recibimos tu pago. Ya lo estamos devolviendo.",
  DEVUELTA: "Tu pedido fue cancelado y tu pago se devolvió.",
  MANUAL: "Tu pedido fue cancelado y el restaurante te devolvió el dinero.",
  MANUAL_PENDIENTE: "Contacta al restaurante: te devolveremos tu dinero manualmente.",
};

/** El backend sirve Socket.IO en la raíz, no bajo /api (igual que useTableroCocina). */
const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(
  /\/api\/?$/,
  ""
);

/**
 * /pedido/:codigo/seguimiento — RF-PED-05/RF-PAG-02, HU-20/HU-26 CA2 y CA3.
 * Carga el pedido por su código público (funciona para invitado y cliente
 * autenticado) y se mantiene sincronizado por Socket.IO (room `pedido_<id>`,
 * evento `pedido_actualizado`) — reemplaza el polling cada 30s de la
 * pantalla heredada `EstadoPedidoPage` (esa sigue existiendo solo para el
 * flujo viejo de `/takeaway`).
 */
export default function SeguimientoPedidoPage() {
  const { codigo } = useParams();
  const navigate = useNavigate();
  const accessToken = useAuthStore((state) => state.accessToken);
  const tokenSeguimiento = obtenerTokenSeguimiento(codigo);

  const [pedido, setPedido] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [conectado, setConectado] = useState(false);

  const cargar = useCallback(() => {
    return pagoService
      .obtenerPorCodigo(codigo, tokenSeguimiento)
      .then((datos) => {
        setPedido(datos);
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [codigo, tokenSeguimiento]);

  useEffect(() => {
    let activo = true;
    setLoading(true);
    cargar().finally(() => activo && setLoading(false));
    return () => {
      activo = false;
    };
  }, [cargar]);

  // Respaldo del webhook: mientras el pago siga pendiente se vuelve a consultar cada 6 s. El backend concilia
  // con Mercado Pago (máx. 1 consulta cada 5 s por pedido); al aprobarse, el pedido pasa solo a "Confirmado".
  const pagoPendiente =
    pedido?.estado_pago === "PENDIENTE" &&
    pedido?.estado !== "CANCELADO" &&
    pedido?.ultimo_pago?.estado !== "FALLIDO";
  useEffect(() => {
    if (!pagoPendiente) return undefined;
    const intervalo = setInterval(cargar, 6000);
    return () => clearInterval(intervalo);
  }, [pagoPendiente, cargar]);

  useEffect(() => {
    if (["ENTREGADO", "CANCELADO"].includes(pedido?.estado)) {
      eliminarTokenSeguimiento(codigo);
    }
  }, [codigo, pedido?.estado]);

  // Socket.IO: se une recién cuando ya se conoce el `id` (lo trae el fetch
  // por código de arriba). Reconexión con el mismo criterio que
  // useTableroCocina (Paso 12): al reconectar, reunirse a la room y
  // resincronizar por si se perdió algún evento mientras estuvo desconectado.
  useEffect(() => {
    if (!pedido?.id) return undefined;

    const socket = io(SOCKET_URL, {
      // Socket.IO vuelve a evaluar auth en cada reconnect. Así usa un JWT
      // recién renovado, o el token local del invitado si no hay sesión.
      auth: (callback) => {
        const tokenActual = useAuthStore.getState().accessToken;
        callback(
          tokenActual
            ? { token: tokenActual }
            : {
                pedido_codigo: codigo,
                seguimiento_token: obtenerTokenSeguimiento(codigo) || tokenSeguimiento,
              }
        );
      },
      transports: ["websocket", "polling"],
    });
    let primeraConexion = true;

    const unirse = () => socket.emit("seguir_pedido", { pedido_id: pedido.id });

    socket.on("connect", () => {
      setConectado(true);
      unirse();
      if (primeraConexion) {
        primeraConexion = false;
      } else {
        cargar();
      }
    });
    socket.on("disconnect", () => setConectado(false));
    socket.on("connect_error", () => setConectado(false));

    socket.on("pedido_actualizado", (payload) => {
      if (payload.pedido_id !== pedido.id) return;
      setPedido((prev) =>
        prev ? { ...prev, estado: payload.estado, estado_pago: payload.estado_pago } : prev
      );
    });

    return () => {
      socket.emit("dejar_pedido", { pedido_id: pedido.id });
      socket.disconnect();
    };
  }, [pedido?.id, codigo, tokenSeguimiento, accessToken, cargar]);

  if (loading && !pedido) return <LoadingPage message="Cargando tu pedido..." />;

  if (error && !pedido) {
    return (
      <div className="page-container max-w-lg mx-auto">
        <Alert variant="error">{error}</Alert>
        <Link to="/" className="block text-center mt-4 text-brand-orange">
          ← Volver a la carta
        </Link>
      </div>
    );
  }

  // `pedidos.estado_pago` solo transiciona PENDIENTE -> CONFIRMADO (ver
  // pago_service._confirmar_pago); un intento rechazado queda marcado en el
  // propio registro `pagos` (`ultimo_pago.estado`), nunca en el pedido. Por
  // eso el "fallido" de esta pantalla mira `ultimo_pago`, no `estado_pago`.
  const pagoConfirmado = pedido.estado_pago === "CONFIRMADO";
  const pagoFallido = !pagoConfirmado && pedido.ultimo_pago?.estado === "FALLIDO";
  const estadoPagoMostrado = pagoFallido ? "FALLIDO" : pedido.estado_pago;
  const estadoPagoInfo = ESTADOS_PAGO[estadoPagoMostrado] || {};
  const estadoInfo = ESTADOS_PEDIDO_CLIENTE[pedido.estado] || {};
  const pasoActual = PASOS_SEGUIMIENTO_PEDIDO.indexOf(pedido.estado);
  const desglose = desglosePedido(pedido);

  function reintentarPago() {
    navigate(`/checkout/pago?codigo=${encodeURIComponent(pedido.codigo)}`, {
      state: { pedidoId: pedido.id, codigo: pedido.codigo, total: pedido.total },
    });
  }

  return (
    <div className="page-container max-w-2xl mx-auto">
      <div className="flex items-center justify-between mb-6 flex-wrap gap-3">
        <h1 className="font-display text-2xl font-bold text-brand-brick flex items-center gap-2">
          <Package className="h-7 w-7 text-brand-orange" />
          Seguimiento de pedido
        </h1>
        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors duration-200 ${
            conectado ? "bg-brand-surface text-brand-success border border-brand-success" : "bg-brand-surface text-brand-error border border-brand-error"
          }`}
        >
          {conectado ? <Radio className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {conectado ? "En vivo" : "Reconectando…"}
        </span>
      </div>

      <Card className="shadow-elevated mb-6">
        <CardHeader>
          <div className="flex items-center justify-between flex-wrap gap-2">
            <CardTitle>{pedido.codigo}</CardTitle>
            <div className="flex gap-2">
              <Badge variant={estadoPagoInfo.variant}>{estadoPagoInfo.label}</Badge>
              {pagoConfirmado && <Badge className={estadoInfo.color}>{estadoInfo.label}</Badge>}
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {pagoFallido && (
            <Alert variant="error">
              <p className="font-medium mb-2">Tu pago no se pudo confirmar.</p>
              <p className="mb-3">
                Tu pedido sigue reservado con el mismo código — puedes intentar pagarlo de nuevo.
              </p>
              <Button variant="orange" size="sm" onClick={reintentarPago}>
                Reintentar pago
              </Button>
            </Alert>
          )}

          {pedido.estado === "CANCELADO" && AVISOS_DEVOLUCION[pedido.devolucion] && (
            <Alert variant={pedido.devolucion === "MANUAL_PENDIENTE" ? "warning" : "info"} data-aviso-devolucion={pedido.devolucion}>
              {AVISOS_DEVOLUCION[pedido.devolucion]}
            </Alert>
          )}

          {pedido.estado_pago === "PENDIENTE" && !pagoFallido && (
            <Alert variant="info">
              Estamos confirmando tu pago con Mercado Pago. Esto puede tardar unos segundos —
              esta pantalla se actualiza sola, no hace falta recargar.
            </Alert>
          )}

          {pagoConfirmado && pedido.estado !== "CANCELADO" && (
            <div className="flex items-center justify-between px-2">
              {PASOS_SEGUIMIENTO_PEDIDO.map((paso, i) => {
                const info = ESTADOS_PEDIDO_CLIENTE[paso];
                const activo = i <= pasoActual;
                return (
                  <div key={paso} className="flex flex-col items-center flex-1">
                    <div
                      className={`h-8 w-8 rounded-full flex items-center justify-center text-xs font-bold ${
                        activo ? "bg-brand-orange text-brand-surface" : "bg-brand-line text-brand-muted"
                      }`}
                    >
                      {i + 1}
                    </div>
                    <span className="text-xs text-brand-muted mt-1 text-center hidden sm:block">
                      {info.label}
                    </span>
                  </div>
                );
              })}
            </div>
          )}

          <div className="border-t border-brand-line pt-4">
            <p className="text-sm text-brand-muted mb-2">{MODALIDAD_LABELS[pedido.modalidad]}</p>
            <h3 className="font-semibold text-brand-brick mb-2">Detalle del pedido</h3>
            {(pedido.items || []).map((item) => (
              <div key={item.id} className="flex justify-between text-sm py-1">
                <span>
                  {item.cantidad}x {item.nombre_producto}
                </span>
                <span>{formatearPrecio(item.subtotal)}</span>
              </div>
            ))}
            {desglose && (
              <div className="mt-2 space-y-1 border-t border-brand-line pt-2 text-base" data-desglose-pedido>
                {desglose.map((fila) => (
                  <div key={fila.clave} className="flex justify-between" data-desglose={fila.clave}>
                    <span>{fila.etiqueta}</span>
                    <span>{fila.negativo ? "-" : ""}{formatearPrecio(fila.monto)}</span>
                  </div>
                ))}
              </div>
            )}
            <div className="flex justify-between font-bold text-brand-orange mt-2 pt-2 border-t">
              <span>Total</span>
              <span>{formatearPrecio(pedido.total)}</span>
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-col items-center gap-3 sm:flex-row sm:justify-center">
        {(pagoConfirmado || pedido.estado_pago === "REEMBOLSADO") && pedido.modalidad !== "EN_MESA" && (
          <Link to={"/pedido/" + encodeURIComponent(pedido.codigo) + "/comprobante"}>
            <Button variant="orange">Ver comprobante</Button>
          </Link>
        )}
        <CancelarPedido pedido={pedido} tokenSeguimiento={tokenSeguimiento} onCancelado={cargar} />
        <Link to="/">
          <Button variant="outline">Volver a la carta</Button>
        </Link>
      </div>
    </div>
  );
}
