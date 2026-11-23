import { useState } from "react";
import { HandCoins } from "lucide-react";
import { adminService } from "@/services/adminService";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Spinner";

const MENSAJES = {
  YA_REEMBOLSADO: "Este pago ya fue devuelto.",
  PEDIDO_NO_CANCELADO: "La devolución manual solo aplica a un pago cobrado sobre un pedido cancelado.",
  MOTIVO_OBLIGATORIO: "Indica el motivo de la devolución manual.",
  REEMBOLSO_AUTOMATICO_DISPONIBLE: "Este pago se reembolsa automáticamente; usa Reembolsar.",
  PAGO_NO_CONFIRMADO: "Solo se puede registrar la devolución de un pago confirmado.",
  PAGO_NO_ENCONTRADO: "No se encontró el pago.",
};

/**
 * Devolución manual (V18, V18c): el administrador registra que devolvió el dinero por fuera de la pasarela (p. ej. un
 * PagoEfectivo). Aparece cuando el backend lo permite (`pago.devolucion_manual_disponible`): pago CONFIRMADO sobre un
 * pedido CANCELADO (cualquier método) o sobre uno activo/entregado con un método NO reembolsable. Si el pedido está
 * activo, se cancela; si ya fue entregado, no cambia de estado.
 */
export function DevolucionManual({ pedido, onRegistrada }) {
  const pago = pedido?.pago;
  const [abierto, setAbierto] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [confirmado, setConfirmado] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState("");
  const [resultado, setResultado] = useState(null);

  if (!pago?.devolucion_manual_disponible && !abierto) return null;
  const activo = ["RECIBIDO", "EN_PREPARACION", "LISTO"].includes(pedido?.estado);
  const entregado = pedido?.estado === "ENTREGADO";

  const cerrar = () => {
    // El padre recarga el detalle al cerrar el resultado (recargarlo antes desmontaría este diálogo).
    if (resultado) onRegistrada?.(resultado);
    setAbierto(false);
    setError("");
    setResultado(null);
    setMotivo("");
    setConfirmado(false);
  };

  const confirmar = async () => {
    if (!motivo.trim()) {
      setError(MENSAJES.MOTIVO_OBLIGATORIO);
      return;
    }
    setEnviando(true);
    setError("");
    try {
      setResultado(await adminService.devolucionManual(pago.id, motivo.trim()));
    } catch (err) {
      setError(MENSAJES[err?.response?.data?.codigo] || getErrorMessage(err));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <>
      {pago?.devolucion_manual_disponible && (
        <div className="space-y-2" data-pago-por-devolver={pago.por_devolver ? "" : undefined}>
          <Alert variant="warning">
            {pago.por_devolver
              ? "Este pago se cobró sobre un pedido cancelado y todavía no se devolvió. Puedes reembolsarlo desde aquí (tarjeta o Yape) o registrar la devolución manual si ya devolviste el dinero."
              : "Este pago no admite reembolso automático. Si ya devolviste el dinero al cliente, registra la devolución manual."}
          </Alert>
          <Button type="button" variant="outline" size="sm" onClick={() => setAbierto(true)} data-devolucion-manual>
            <HandCoins className="h-4 w-4" aria-hidden="true" />
            Marcar devolución manual
          </Button>
        </div>
      )}
      <Modal open={abierto} onClose={cerrar} title={`Devolución manual del pedido ${pedido.codigo}`}>
        {resultado ? (
          <div className="space-y-4" data-devolucion-hecha>
            <Alert variant="success">
              Devolución manual registrada ({formatearPrecio(resultado.pago.monto)}). El pago quedó como reembolsado{resultado.pedido_cancelado ? " y el pedido se canceló" : ""}.
            </Alert>
            <Button type="button" variant="orange" className="w-full" onClick={cerrar}>
              Cerrar
            </Button>
          </div>
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-brand-ink">
              Registra que ya devolviste <strong>{formatearPrecio(pago?.monto)}</strong> al cliente por fuera de la
              pasarela de pago. No se llama a Mercado Pago.
            </p>
            {activo && (
              <Alert variant="warning" data-aviso-cancela>
                El pedido {pedido.codigo} se cancelará (sale de cocina y se avisa al cliente).
              </Alert>
            )}
            {entregado && (
              <Alert variant="info">El pedido ya fue entregado: no se cancela, solo se marca el pago como devuelto.</Alert>
            )}
            <div>
              <label htmlFor="motivo-devolucion" className="block text-sm font-medium text-brand-ink mb-1">
                Motivo (obligatorio)
              </label>
              <Textarea
                id="motivo-devolucion"
                value={motivo}
                maxLength={200}
                rows={3}
                onChange={(e) => setMotivo(e.target.value)}
                placeholder="Por ejemplo: devuelto en efectivo en el local"
              />
            </div>
            <label className="flex items-start gap-2 text-sm text-brand-ink">
              <input
                type="checkbox"
                className="mt-1"
                checked={confirmado}
                onChange={(e) => setConfirmado(e.target.checked)}
                data-confirmar-devolucion
              />
              Ya devolví el dinero al cliente
            </label>
            {error && <Alert variant="error">{error}</Alert>}
            <div className="flex flex-col gap-3 sm:flex-row">
              <Button type="button" variant="outline" className="flex-1" onClick={cerrar} disabled={enviando}>
                Volver
              </Button>
              <Button type="button" variant="orange" className="flex-1" onClick={confirmar} disabled={enviando || !confirmado}>
                {enviando ? "Registrando..." : "Registrar devolución"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </>
  );
}
