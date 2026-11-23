import { Sparkles } from "lucide-react";
import { TarjetaPlatillo } from "./TarjetaPlatillo";

/**
 * Plato recomendado de HOY (HU-14), destacado al inicio de la carta. Si se agotó, la tarjeta lo muestra con
 * «Agotado» (no se oculta); si el producto se desactivó, el backend ya no lo envía.
 */
export function RecomendadoDelDia({ platillo, onAgregar, opiniones }) {
  if (!platillo) return null;
  return (
    <section
      aria-labelledby="recomendado-titulo"
      data-recomendado-del-dia
      className="mb-12 rounded-2xl border border-brand-orange/30 bg-brand-cream/60 p-4 sm:p-6"
    >
      <h2 id="recomendado-titulo" className="font-display text-2xl font-bold text-brand-brick flex items-center gap-2 mb-4">
        <Sparkles className="h-5 w-5 text-brand-orange" aria-hidden="true" />
        Recomendado de hoy
      </h2>
      <div className="max-w-sm">
        <TarjetaPlatillo platillo={platillo} showAdd={Boolean(onAgregar)} onAgregar={onAgregar} opiniones={opiniones} />
      </div>
    </section>
  );
}
