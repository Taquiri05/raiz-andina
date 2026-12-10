import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { io } from "socket.io-client";
import { VistaSeguimientoPedido } from "@/components/pedido/VistaSeguimientoPedido";
import { CancelarPedido } from "@/components/pedidos/CancelarPedido";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Spinner";
import { useConsultaSeguimiento } from "@/hooks/useConsultaSeguimiento";
import { pagoService } from "@/services/pagoService";
import { obtenerTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { useAuthStore } from "@/store/authStore";
import { accionPagoPedido, estadoPedidoFinal } from "@/utils/seguimientoPedido";

const AVISOS_DEVOLUCION = {
  EN_CURSO: "Tu pedido venció, pero recibimos tu pago. Ya lo estamos devolviendo.",
  DEVUELTA: "Tu pedido fue cancelado y tu pago se devolvió.",
  MANUAL: "Tu pedido fue cancelado y el restaurante te devolvió el dinero.",
  MANUAL_PENDIENTE: "Contacta al restaurante: te devolveremos tu dinero manualmente.",
};

const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(/\/api\/?$/, "");

export default function SeguimientoPedidoPage({ destino = "/#carta" } = {}) {
  const { codigo } = useParams();
  const navigate = useNavigate();
  const accessToken = useAuthStore((estado) => estado.accessToken);
  const { pedido, error, cargando, actualizadoEn, cargar, actualizarEstado } = useConsultaSeguimiento(codigo, pagoService.obtenerPorCodigo);
  const [conectado, setConectado] = useState(false);
  const pedidoId = pedido?.id;
  const finalizado = estadoPedidoFinal(pedido?.estado);
  const accionPago = accionPagoPedido(pedido);
  const pagoFallido = accionPago === "REINTENTAR";
  const pagoPendiente = accionPago && !pagoFallido;
  const avisoDevolucion = pedido?.estado === "CANCELADO" && AVISOS_DEVOLUCION[pedido.devolucion];

  useEffect(() => {
    if (!pagoPendiente) return undefined;
    const intervalo = window.setInterval(cargar, 6000);
    return () => window.clearInterval(intervalo);
  }, [pagoPendiente, cargar]);

  useEffect(() => {
    setConectado(false);
    if (!pedidoId || finalizado) return undefined;

    // El servidor reevalúa la credencial y se vuelve a unir a la sala al reconectar.
    const socket = io(SOCKET_URL, {
      auth: (callback) => {
        const token = useAuthStore.getState().accessToken;
        callback(token ? { token } : { pedido_codigo: codigo, seguimiento_token: obtenerTokenSeguimiento(codigo) });
      },
      transports: ["websocket", "polling"],
    });
    let primeraConexion = true;

    socket.on("connect", () => {
      setConectado(true);
      socket.emit("seguir_pedido", { pedido_id: pedidoId });
      if (primeraConexion) primeraConexion = false;
      else cargar();
    });
    socket.on("disconnect", () => setConectado(false));
    socket.on("connect_error", () => setConectado(false));
    socket.on("pedido_actualizado", actualizarEstado);

    return () => {
      socket.emit("dejar_pedido", { pedido_id: pedidoId });
      socket.disconnect();
    };
  }, [pedidoId, codigo, accessToken, cargar, actualizarEstado, finalizado]);

  const origen = destino === "/takeaway" ? "&origen=takeaway" : "";
  const reintentarPago = () => navigate(`/checkout/pago?codigo=${encodeURIComponent(pedido.codigo)}${origen}`, {
    state: { pedidoId: pedido.id, codigo: pedido.codigo, total: pedido.total },
  });

  return (
    <VistaSeguimientoPedido pedido={pedido} error={error} cargando={cargando} actualizadoEn={actualizadoEn}
      conectado={conectado} esperarPago onActualizar={!finalizado || accessToken ? cargar : undefined} destino={destino}
      accionesPedido={pedido && <CancelarPedido pedido={pedido} tokenSeguimiento={obtenerTokenSeguimiento(codigo)} onCancelado={cargar} className="seguimiento-cancelar" />}
      avisosPago={(
        <>
          {pagoFallido && !finalizado && (
            <Alert variant="error">
              <p className="font-medium">Tu pago no se pudo confirmar.</p>
              <p className="mb-3">Tu pedido sigue reservado con el mismo código. Puedes intentar pagarlo de nuevo.</p>
              <Button type="button" variant="orange" size="sm" onClick={reintentarPago}>Reintentar pago</Button>
            </Alert>
          )}
          {avisoDevolucion && (
            <Alert variant={pedido.devolucion === "MANUAL_PENDIENTE" ? "warning" : "info"} data-aviso-devolucion={pedido.devolucion}>
              {avisoDevolucion}
            </Alert>
          )}
          {pagoPendiente && (
            <Alert variant="info">
              <p className="mb-3">
                {accionPago === "PAGAR" ? "Aún no has iniciado el pago de este pedido."
                  : accionPago === "INSTRUCCIONES" ? "Consulta las instrucciones del ticket que ya generaste."
                    : "Estamos verificando el pago con Mercado Pago. Esta pantalla se actualiza sola."}
              </p>
              <Button type="button" variant="orange" size="sm"
                onClick={accionPago === "CONSULTAR" ? cargar : reintentarPago}>
                {accionPago === "PAGAR" ? "Pagar ahora"
                  : accionPago === "INSTRUCCIONES" ? "Ver instrucciones" : "Consultar estado"}
              </Button>
            </Alert>
          )}
        </>
      )} />
  );
}
