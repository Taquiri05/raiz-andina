/** Esqueleto de carga del dashboard: tarjetas y bloques con la forma final, sin gráficos rotos ni saltos de diseño. */
function Bloque({ className = "" }) {
  return <div className={`animate-pulse rounded-xl bg-brand-line/60 ${className}`} aria-hidden="true" />;
}

export function EsqueletoReporte() {
  return (
    <div className="space-y-6" role="status" aria-live="polite" aria-busy="true" data-esqueleto-reporte>
      <span className="sr-only">Calculando reporte de ventas...</span>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {Array.from({ length: 5 }, (_, i) => <Bloque key={i} className="h-28" />)}
      </div>
      <Bloque className="h-72" />
      <div className="grid gap-6 xl:grid-cols-2">
        <Bloque className="h-56" />
        <Bloque className="h-56" />
      </div>
    </div>
  );
}
