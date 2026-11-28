import { useEffect } from "react";
import { useParams } from "react-router-dom";
import { VistaSeguimientoPedido } from "@/components/pedido/VistaSeguimientoPedido";
import { useConsultaSeguimiento } from "@/hooks/useConsultaSeguimiento";
import { eliminarTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { takeawayService } from "@/services/takeawayService";
import { useAuthStore } from "@/store/authStore";
import { estadoPedidoFinal } from "@/utils/seguimientoPedido";

export default function EstadoPedidoPage() {
  const { codigo } = useParams();
  const accessToken = useAuthStore((estado) => estado.accessToken);
  const { pedido, error, cargando, actualizadoEn, cargar } = useConsultaSeguimiento(codigo, takeawayService.consultarEstado);
  const finalizado = estadoPedidoFinal(pedido?.estado);

  useEffect(() => {
    if (finalizado) {
      eliminarTokenSeguimiento(codigo);
      return undefined;
    }
    const intervalo = window.setInterval(cargar, 30000);
    return () => window.clearInterval(intervalo);
  }, [cargar, codigo, finalizado]);

  return (
    <VistaSeguimientoPedido pedido={pedido} error={error} cargando={cargando} actualizadoEn={actualizadoEn}
      onActualizar={!finalizado || accessToken ? cargar : undefined} destino="/takeaway" />
  );
}
