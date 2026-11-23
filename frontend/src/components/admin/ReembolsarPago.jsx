import { useState } from "react";
import { RotateCcw } from "lucide-react";
import { adminService } from "@/services/adminService";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Spinner";

const MENSAJES = {
  METODO_NO_REEMBOLSABLE: "Este método de pago no admite reembolso automático. Debe gestionarse directamente con el cliente.",
  YA_REEMBOLSADO: "Este pago ya fue reembolsado.",
  PAGO_NO_CONFIRMADO: "Solo se puede reembolsar un pago confirmado.",
  REEMBOLSO_RECHAZADO: "Mercado Pago rechazó el reembolso. No se hizo ningún cambio.",
  ERROR_PASARELA: "No se pudo completar el reembolso con la pasarela de pago. No se hizo ningún cambio; inténtalo de nuevo.",
};

/**
 * Reembolso total de un pago en línea por el administrador (HU-30). Muestra el sello «Reembolsado» si ya se hizo
 * y el botón «Reembolsar» solo cuando el backend dice que el pago es reembolsable.
 */
export function ReembolsarPago({ pedido, onReembolsado }) {
  const pago = pedido?.pago;
  const [abierto, setAbierto] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState("");
  const [resultado, setResultado] = useState(null);

  // Tras reembolsar, el padre recarga el detalle (el pago ya figura REEMBOLSADO): el diálogo abierto debe sobrevivir.
  if (!pago && !abierto) return null;

  if (pago?.estado === "REEMBOLSADO" && !abierto) {
    return (
      <p className="text-sm text-brand-ink" data-pago-reembolsado>
        {pago.manual ? "Devolución manual registrada" : "Pago reembolsado"}
        {pago.reembolsado_at ? ` el ${formatearFechaHora12(pago.reembolsado_at)}` : ""}.
      </p>
    );
  }
  if (!pago?.reembolsable && !abierto) return null;

  const cerrar = () => {
    // El padre recarga el detalle cuando se cierra el resultado (recargarlo antes desmontaría este diálogo).
    if (resultado) onReembolsado?.(resultado);
    setAbierto(false);
    setError("");
    setResultado(null);
    setMotivo("");
  };

  const confirmar = async () => {
    setEnviando(true);
    setError("");
    try {
      const datos = await adminService.reembolsarPago(pago.id, motivo.trim());
      setResultado(datos);
    } catch (err) {
      const codigo = err?.response?.data?.codigo;
      setError(MENSAJES[codigo] || getErrorMessage(err));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <>
      {pago?.reembolsable && (
        <Button type="button" variant="outline" size="sm" onClick={() => setAbierto(true)} data-reembolsar>
          <RotateCcw className="h-4 w-4" aria-hidden="true" />
          Reembolsar
        </Button>
      )}
      <Modal open={abierto} onClose={cerrar} title={`Reembolsar el pedido ${pedido.codigo}`}>
        {resultado ? (
          <div className="space-y-4" data-reembolso-hecho>
            <Alert variant="success">
              Pago reembolsado ({formatearPrecio(resultado.pago.monto)}).{" "}
              {resultado.pedido.estado === "CANCELADO" ? "El pedido quedó cancelado." : "El pedido no cambió de estado."}
            </Alert>
            <Button type="button" variant="orange" className="w-full" onClick={cerrar}>
              Cerrar
            </Button>
          </div>
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-brand-ink">
              Se reembolsará el monto completo: <strong>{formatearPrecio(pago?.monto)}</strong>.
            </p>
            {pedido.estado !== "ENTREGADO" && pedido.estado !== "CANCELADO" && (
              <Alert variant="warning">El pedido se cancelará porque todavía no fue entregado.</Alert>
            )}
            <div>
              <label htmlFor="motivo-reembolso" className="block text-sm font-medium text-brand-ink mb-1">
                Motivo (opcional)
              </label>
              <Textarea
                id="motivo-reembolso"
                value={motivo}
                maxLength={200}
                rows={3}
                onChange={(e) => setMotivo(e.target.value)}
                placeholder="Por ejemplo: pedido equivocado o reclamo del cliente"
              />
            </div>
            {error && <Alert variant="error">{error}</Alert>}
            <div className="flex flex-col gap-3 sm:flex-row">
              <Button type="button" variant="outline" className="flex-1" onClick={cerrar} disabled={enviando}>
                Volver
              </Button>
              <Button type="button" variant="orange" className="flex-1" onClick={confirmar} disabled={enviando}>
                {enviando ? "Reembolsando..." : "Confirmar reembolso"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </>
  );
}
