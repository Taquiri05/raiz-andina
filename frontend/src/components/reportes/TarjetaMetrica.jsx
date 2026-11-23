import { Card, CardContent } from "@/components/ui/Card";
import { CLASE_TONO, variacionVisual } from "@/utils/reportesVentas";

/**
 * Tarjeta de indicador con la comparación contra el periodo anterior de igual duración.
 * `masEsMejor` es false en reembolsos y cancelados: ahí subir es malo. La variación lleva flecha y texto, no solo color.
 */
export function TarjetaMetrica({ etiqueta, valor, descripcion, comparacion, masEsMejor = true }) {
  const variacion = comparacion ? variacionVisual(comparacion, masEsMejor) : null;
  return (
    <Card className="border-t-[3px] border-t-brand-gold">
      <CardContent className="p-4">
        <p className="text-base text-brand-muted">{etiqueta}</p>
        <p className="mt-1 text-3xl font-bold tabular-nums text-brand-brick">{valor}</p>
        {variacion && (
          <p className={`mt-1 text-base font-semibold ${CLASE_TONO[variacion.tono]}`} data-variacion={variacion.tono}>
            <span aria-hidden="true">{variacion.texto}</span>
            <span className="sr-only">{variacion.lectura}</span>
          </p>
        )}
        {descripcion && <p className="mt-1 text-base text-brand-muted">{descripcion}</p>}
      </CardContent>
    </Card>
  );
}
