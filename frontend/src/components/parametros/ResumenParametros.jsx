import { CircleCheck, Clock3, Layers, Settings } from "lucide-react";
import { formatearFechaHora12, formatearFechaLima, formatearHora12 } from "@/utils/fechaHora";

export function ResumenParametros({ resumen, categorias }) {
  const fecha = resumen.ultimaActualizacion;
  const fechaVisible = !fecha ? "Sin cambios registrados" : formatearFechaLima(fecha) === formatearFechaLima(new Date())
    ? `Hoy, ${formatearHora12(fecha)}` : formatearFechaHora12(fecha);
  const metricas = [
    { etiqueta: "Parámetros totales", valor: resumen.total, tono: "ambar", icono: Settings },
    { etiqueta: "Editables", valor: resumen.editables, tono: "verde", icono: CircleCheck },
    { etiqueta: "Categorías", valor: categorias, tono: "violeta", icono: Layers },
    { etiqueta: "Última actualización", valor: fechaVisible, tono: "azul", icono: Clock3 },
  ];

  return (
    <section className="parametros-resumen" aria-label="Resumen de parámetros">
      {metricas.map(({ etiqueta, valor, tono, icono: Icono }) => (
        <div className="parametros-metrica" key={etiqueta} data-tono={tono}>
          <span className="parametros-emblema" aria-hidden="true"><Icono /></span>
          <p>{etiqueta}<strong>{valor}</strong></p>
        </div>
      ))}
    </section>
  );
}
