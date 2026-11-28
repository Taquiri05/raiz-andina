import { useCallback, useEffect, useRef, useState } from "react";
import { getErrorMessage } from "@/services/api";
import { obtenerTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { normalizarPedidoSeguimiento } from "@/utils/seguimientoPedido";

const consultaInicial = { codigo: null, pedido: null, error: "", cargando: true, actualizadoEn: null };

export function useConsultaSeguimiento(codigo, consultar) {
  const [consulta, setConsulta] = useState(consultaInicial);
  const version = useRef(0);

  const cargar = useCallback(async () => {
    const actual = ++version.current;
    setConsulta((anterior) => ({ ...(anterior.codigo === codigo ? anterior : consultaInicial), codigo, cargando: true, error: "" }));
    try {
      const datos = await consultar(codigo, obtenerTokenSeguimiento(codigo));
      if (actual !== version.current) return;
      setConsulta({ codigo, pedido: normalizarPedidoSeguimiento(datos, codigo), error: "", cargando: false, actualizadoEn: new Date() });
    } catch (error) {
      if (actual === version.current) setConsulta((anterior) => ({ ...anterior, error: getErrorMessage(error), cargando: false }));
    }
  }, [codigo, consultar]);

  useEffect(() => {
    cargar();
    return () => { version.current++; };
  }, [cargar]);

  const actualizarEstado = useCallback((evento) => {
    setConsulta((actual) => {
      if (!actual.pedido || actual.codigo !== codigo || actual.pedido.id !== evento.pedido_id) return actual;
      return {
        ...actual,
        pedido: { ...actual.pedido, estado: evento.estado ?? actual.pedido.estado, estado_pago: evento.estado_pago ?? actual.pedido.estado_pago },
        actualizadoEn: new Date(),
      };
    });
  }, [codigo]);

  return { ...(consulta.codigo === codigo ? consulta : consultaInicial), cargar, actualizarEstado };
}
