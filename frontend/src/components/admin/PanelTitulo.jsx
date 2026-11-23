/** Título de página de los paneles de administración: título grande, subtítulo corto y acciones a la derecha. */
export function PanelTitulo({ titulo, children, acciones, className = "" }) {
  return (
    <div className={"flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between " + className}>
      <div className="min-w-0">
        <h2 className="font-display text-3xl font-extrabold leading-tight text-brand-ink">{titulo}</h2>
        {children && <p className="mt-1.5 max-w-3xl text-base text-brand-muted">{children}</p>}
      </div>
      {acciones && <div className="flex shrink-0 flex-wrap items-center gap-2">{acciones}</div>}
    </div>
  );
}
