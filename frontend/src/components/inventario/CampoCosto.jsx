import { Input } from "@/components/ui/Input";

/** «Costo unitario (S/)»: opcional, un solo campo para todos los formularios de entrada de stock. */
export function CampoCosto({ valor, onCambio, error, deshabilitado, nombre, compacto = false, className = "" }) {
  return (
    <label className={(compacto ? "block text-sm" : "block text-base") + " font-semibold text-brand-ink " + className}>
      Costo unitario (S/) <span className="font-normal text-brand-muted">(opcional)</span>
      <Input
        type="number"
        inputMode="decimal"
        min="0"
        step="0.01"
        placeholder="S/ 0.00"
        className="mt-1 min-h-11 text-base"
        value={valor ?? ""}
        onChange={(e) => onCambio(e.target.value)}
        error={error}
        disabled={deshabilitado}
        aria-label={nombre ? `Costo unitario de ${nombre}` : "Costo unitario"}
        data-campo-costo
      />
      {error && <span className="mt-1 block text-sm text-brand-error" role="alert">{error}</span>}
    </label>
  );
}
