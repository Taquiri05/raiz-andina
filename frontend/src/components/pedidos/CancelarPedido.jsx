import { useState } from "react";
import { pedidoService } from "@/services/pedidoService";
import { getErrorMessage } from "@/services/api";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Spinner";

/**
 * Cancelar un pedido propio (HU-24). Solo se ofrece si el pedido está RECIBIDO y no es en mesa.
 * Si ya está pagado en línea avisa que se reembolsará el monto; el reembolso es automático y sincrónico:
 * si la pasarela falla o el método no lo admite, el pedido NO se cancela y el mensaje del servidor lo explica.
 */
export function CancelarPedido({ pedido, tokenSeguimiento, onCancelado, tamano = "md", className }) {
  const [abierto, setAbierto] = useState(false);
  const [cancelando, setCancelando] = useState(false);
  const [error, setError] = useState("");
  const [resultado, setResultado] = useState(null);

  const elegible = Boolean(pedido) && pedido.estado === "RECIBIDO" && pedido.modalidad !== "EN_MESA";
  // Tras cancelar, el padre recarga el pedido y deja de ser elegible: el diálogo abierto debe sobrevivir.
  if (!elegible && !abierto) return null;
  const pagado = pedido.estado_pago === "CONFIRMADO" || resultado?.reembolsado === true;

  const confirmar = async () => {
    setCancelando(true);
    setError("");
    try {
      const datos = await pedidoService.cancelarCliente(pedido.id, tokenSeguimiento);
      setResultado(datos);
      onCancelado?.(datos);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCancelando(false);
    }
  };

  const cerrar = () => {
    setAbierto(false);
    setError("");
    setResultado(null);
  };

  return (
    <>
      {elegible && (
        <Button type="button" variant="outline" size={tamano === "sm" ? "sm" : undefined} className={className} onClick={() => setAbierto(true)} data-cancelar-pedido>
          Cancelar pedido
        </Button>
      )}
      <Modal open={abierto} onClose={cerrar} title={`Cancelar el pedido ${pedido.codigo}`}>
        {resultado ? (
          <div className="space-y-4" data-pedido-cancelado>
            <Alert variant="success">
              {resultado.reembolsado ? "Pedido cancelado. Tu reembolso fue procesado." : "Pedido cancelado."}
            </Alert>
            <Button type="button" variant="orange" className="w-full" onClick={cerrar}>
              Cerrar
            </Button>
          </div>
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-brand-ink">
              ¿Seguro que quieres cancelar este pedido? Solo se puede cancelar mientras no se empiece a preparar.
            </p>
            {pagado && (
              <Alert variant="info" data-aviso-reembolso>
                Se reembolsará el monto pagado.
              </Alert>
            )}
            {error && <Alert variant="error">{error}</Alert>}
            <div className="flex flex-col gap-3 sm:flex-row">
              <Button type="button" variant="outline" className="flex-1" onClick={cerrar} disabled={cancelando}>
                No, volver
              </Button>
              <Button type="button" variant="orange" className="flex-1" onClick={confirmar} disabled={cancelando}>
                {cancelando ? "Cancelando..." : "Sí, cancelar pedido"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </>
  );
}
