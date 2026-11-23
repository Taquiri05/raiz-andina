import { useEffect, useState } from "react";
import { Ticket, X } from "lucide-react";
import { fidelizacionService } from "@/services/fidelizacionService";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Spinner";

/**
 * Campo "Cupón" del carrito, solo para clientes con sesión (RN-13). Valida contra
 * el servidor para mostrar el descuento; el cupón se consume recién al confirmar el pedido.
 */
export function CuponCheckout({ subtotal, aplicado, onAplicar, onQuitar }) {
  const [codigo, setCodigo] = useState("");
  const [disponibles, setDisponibles] = useState([]);
  const [error, setError] = useState("");
  const [validando, setValidando] = useState(false);

  useEffect(() => {
    let vigente = true;
    fidelizacionService
      .cupones("DISPONIBLE")
      .then((lista) => vigente && setDisponibles(lista))
      .catch(() => vigente && setDisponibles([]));
    return () => {
      vigente = false;
    };
  }, []);

  const aplicar = async (valor) => {
    const limpio = (valor ?? codigo).trim();
    if (!limpio) {
      setError("Escribe el código de tu cupón.");
      return;
    }
    setValidando(true);
    setError("");
    try {
      const resultado = await fidelizacionService.validarCupon(limpio, subtotal);
      onAplicar({ codigo: resultado.cupon.codigo, descuento: resultado.descuento, nombre: resultado.cupon.nombre });
      setCodigo("");
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setValidando(false);
    }
  };

  return (
    <Card>
      <CardContent className="space-y-3 pt-6" data-seccion="cupon-checkout">
        <h2 className="flex items-center gap-2 font-semibold text-brand-brick">
          <Ticket className="h-4 w-4 text-brand-orange" aria-hidden="true" /> Cupón de descuento
        </h2>
        {aplicado ? (
          <div className="flex items-center justify-between gap-3 rounded-lg border border-brand-success bg-brand-surface p-3 text-sm text-brand-success" role="status">
            <span>
              Cupón <strong className="font-mono">{aplicado.codigo}</strong> aplicado: −{formatearPrecio(aplicado.descuento)}
            </span>
            <button
              type="button"
              onClick={onQuitar}
              aria-label="Quitar cupón"
              className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg hover:bg-brand-cream focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        ) : (
          <>
            <div className="flex gap-2">
              <label htmlFor="cupon-codigo" className="sr-only">Código del cupón</label>
              <Input
                id="cupon-codigo"
                value={codigo}
                onChange={(e) => setCodigo(e.target.value.toUpperCase())}
                placeholder="Código del cupón"
                maxLength={20}
                autoComplete="off"
              />
              <Button type="button" variant="outline" disabled={validando} onClick={() => aplicar()}>
                {validando ? "Validando…" : "Aplicar"}
              </Button>
            </div>
            {disponibles.length > 0 && (
              <div className="flex flex-wrap gap-2" aria-label="Tus cupones disponibles">
                {disponibles.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => aplicar(c.codigo)}
                    className="min-h-11 rounded-full border border-brand-line bg-brand-surface px-3 text-sm text-brand-brick hover:border-brand-orange focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange"
                  >
                    {c.nombre} · <span className="font-mono">{c.codigo}</span>
                  </button>
                ))}
              </div>
            )}
          </>
        )}
        {error && <Alert variant="error">{error}</Alert>}
      </CardContent>
    </Card>
  );
}
