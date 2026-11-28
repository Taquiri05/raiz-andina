import { CLASE_TONO, variacionVisual } from "@/utils/reportesVentas";

/**
 * Tarjeta de indicador con la comparación contra el periodo anterior de igual duración.
 * `masEsMejor` es false en reembolsos y cancelados: ahí subir es malo. La variación lleva flecha y texto, no solo color.
 */
export function TarjetaMetrica({ icono: Icono, principal, etiqueta, valor, descripcion, comparacion, masEsMejor = true, tono }) {
  const variacion = comparacion ? variacionVisual(comparacion, masEsMejor) : null;
  return (
    <div className="reporte-metrica" data-principal={Boolean(principal)} data-tono={tono}>
      <span className="reporte-metrica-icono"><Icono aria-hidden="true" /></span>
      <div>
        <p className="reporte-metrica-etiqueta">{etiqueta}</p>
        <p className="reporte-metrica-valor">{valor}</p>
        {variacion && (
          <p className={`reporte-variacion ${CLASE_TONO[variacion.tono]}`} data-variacion={variacion.tono}>
            <span aria-hidden="true">{variacion.texto}</span>
            <span className="sr-only">{variacion.lectura}</span>
          </p>
        )}
        {descripcion && <p className="reporte-metrica-descripcion">{descripcion}</p>}
      </div>
    </div>
  );
}
