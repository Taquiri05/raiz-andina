import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { RotateCcw } from "lucide-react";
import { pedidoService } from "@/services/pedidoService";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { useSedeStore } from "@/store/sedeStore";
import { useCarritoStore } from "@/store/carritoStore";
import { construirAviso, tipoConfirmacion } from "@/utils/repetirPedido";
import { Button } from "@/components/ui/Button";
import { Alert, Spinner } from "@/components/ui/Spinner";

const TEXTO_CONFIRMACION = {
  cambiar_sede: (sede) => `Esto cambiará tu sede a ${sede}. ¿Continuar?`,
  reemplazar: () => "Esto reemplazará los productos que tienes en el carrito. ¿Continuar?",
  cambiar_y_reemplazar: (sede) =>
    `Esto cambiará tu sede a ${sede} y reemplazará los productos que tienes en el carrito. ¿Continuar?`,
};

/**
 * Botón "Repetir pedido" (HU-23, CA1-CA5). Primero consulta el endpoint de solo lectura;
 * el carrito y la sede no cambian hasta que el cliente confirma (si hace falta confirmar).
 */
export function RepetirPedido({ pedidoId, className }) {
  const navigate = useNavigate();
  const [cargando, setCargando] = useState(false);
  const [mensaje, setMensaje] = useState("");
  const [pendiente, setPendiente] = useState(null); // { respuesta, tipo }

  const aplicar = async (respuesta) => {
    // La sede completa (dirección, horario) sale de la lista pública; si no está, se usa lo mínimo.
    let sede = { id: respuesta.sede.id, nombre: respuesta.sede.nombre };
    try {
      const sedes = await sedeService.listar();
      sede = sedes.find((s) => s.id === respuesta.sede.id) || sede;
    } catch {
      /* se conserva la sede mínima: el carrito sigue funcionando */
    }
    // Primero la sede y luego los productos, sin pasar por sincronizarSede (no avisa "carrito vaciado").
    useSedeStore.getState().elegirSede(sede);
    useCarritoStore.getState().reemplazarCarrito(respuesta.sede.id, respuesta.items_agregables);
    navigate("/carrito", { state: { avisoRepetir: construirAviso(respuesta) } });
  };

  const onRepetir = async () => {
    setMensaje("");
    setPendiente(null);
    setCargando(true);
    try {
      const respuesta = await pedidoService.repetir(pedidoId);
      if (respuesta.items_agregables.length === 0) {
        const motivos = respuesta.items_no_disponibles.length;
        setMensaje(
          `No pudimos repetir este pedido: ${motivos === 1 ? "su producto ya no está disponible" : "sus productos ya no están disponibles"}.`
        );
        return;
      }
      const tipo = tipoConfirmacion({
        sedeActualId: useSedeStore.getState().sedeId,
        sedeDestinoId: respuesta.sede.id,
        cantidadItemsCarrito: useCarritoStore.getState().items.length,
      });
      if (tipo === "ninguna") {
        await aplicar(respuesta);
        return;
      }
      setPendiente({ respuesta, tipo });
    } catch (err) {
      if (err?.response?.status === 409 && err.response.data?.codigo === "SEDE_INACTIVA") {
        setMensaje("Esa sede ya no está disponible");
      } else {
        setMensaje(getErrorMessage(err));
      }
    } finally {
      setCargando(false);
    }
  };

  return (
    <div className="space-y-2" data-repetir-pedido>
      <Button type="button" variant="orange" className={`w-full sm:w-auto ${className || ""}`} disabled={cargando} onClick={onRepetir}>
        {cargando ? <Spinner size="sm" /> : (<><RotateCcw className="h-4 w-4 mr-2" aria-hidden="true" />Repetir pedido</>)}
      </Button>

      <div role="status" aria-live="polite">
        {mensaje && <Alert variant="warning">{mensaje}</Alert>}
      </div>

      {pendiente && (
        <div className="rounded-lg border border-brand-line bg-brand-surface p-4 space-y-3" role="group" aria-label="Confirmar repetir pedido">
          <p className="text-sm text-brand-ink">
            {TEXTO_CONFIRMACION[pendiente.tipo](pendiente.respuesta.sede.nombre)}
          </p>
          <div className="flex flex-col gap-3 sm:flex-row">
            <Button type="button" variant="orange" onClick={() => aplicar(pendiente.respuesta)}>
              Sí, continuar
            </Button>
            <Button type="button" variant="outline" onClick={() => setPendiente(null)}>
              No, dejar todo como está
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
