import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";

const TAMANOS = [10, 20, 50, 100];
const ANCHO_VENTANA = 5;

export function PaginacionAuditoria({ resultado, cargando, onPagina, onTamano }) {
  const { page, pages, total, items, per_page } = resultado;
  const paginas = Math.max(pages, 1);
  const inicio = Math.max(1, Math.min(page - 2, paginas - ANCHO_VENTANA + 1));
  const opciones = Array.from({ length: Math.min(paginas, ANCHO_VENTANA) }, (_, indice) => inicio + indice);
  const primero = (page - 1) * per_page + 1;
  const ultimo = Math.min(total, primero + items.length - 1);
  const navegar = (destino) => { if (!cargando && destino !== page) onPagina(destino); };

  return (
    <nav className="auditoria-paginacion" aria-label="Paginación de auditoría">
      <p className="auditoria-rango">{items.length ? <>Mostrando <strong>{primero}–{ultimo} de {total}</strong> resultados</> : "0 resultados en esta página"}</p>
      <label className="auditoria-tamano">
        Resultados por página
        <Select value={per_page} aria-disabled={cargando || undefined} onChange={(evento) => { if (!cargando) onTamano(Number(evento.target.value)); }}>
          {TAMANOS.map((tamano) => <option value={tamano} key={tamano}>{tamano}</option>)}
        </Select>
      </label>
      <div className="auditoria-paginas">
        {[
          ["Primera página", ChevronsLeft, 1],
          ["Anterior", ChevronLeft, Math.max(1, page - 1)],
        ].map(([etiqueta, Icono, destino]) => (
          <Button key={etiqueta} type="button" variant="outline" size="icon" aria-label={etiqueta} aria-disabled={cargando || undefined} disabled={page === 1} onClick={() => navegar(destino)}><Icono aria-hidden="true" /></Button>
        ))}
        {opciones.map((opcion) => (
          <Button key={opcion} type="button" variant={opcion === page ? "default" : "outline"} size="icon"
            aria-label={`Página ${opcion}`} aria-current={opcion === page ? "page" : undefined} aria-disabled={cargando || undefined} onClick={() => navegar(opcion)}>
            {opcion}
          </Button>
        ))}
        {[
          ["Siguiente", ChevronRight, Math.min(paginas, page + 1)],
          ["Última página", ChevronsRight, paginas],
        ].map(([etiqueta, Icono, destino]) => (
          <Button key={etiqueta} type="button" variant="outline" size="icon" aria-label={etiqueta} aria-disabled={cargando || undefined} disabled={page >= paginas} onClick={() => navegar(destino)}><Icono aria-hidden="true" /></Button>
        ))}
      </div>
    </nav>
  );
}
