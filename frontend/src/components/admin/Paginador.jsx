import { Button } from "@/components/ui/Button";

/**
 * Pie de paginación de listados administrativos: «N registros · Página X de Y»
 * con Anterior/Siguiente (mismo patrón que Auditoría).
 */
export function Paginador({ total, page, pages, onChange, cargando = false, etiqueta = "registros" }) {
  const totalPaginas = Math.max(pages || 1, 1);
  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-3" data-paginador>
      <p role="status" className="text-sm text-brand-muted">
        {total} {etiqueta} · Página {page} de {totalPaginas}
      </p>
      <div className="flex gap-2">
        <Button variant="outline" disabled={cargando || page <= 1} onClick={() => onChange(page - 1)}>Anterior</Button>
        <Button variant="outline" disabled={cargando || page >= totalPaginas} onClick={() => onChange(page + 1)}>Siguiente</Button>
      </div>
    </div>
  );
}
