import { cn } from "@/lib/utils";

export function FiltroCategorias({ categorias, activa, onChange }) {
  return (
    <div className="flex flex-wrap gap-2">
      <button
        type="button"
        onClick={() => onChange(null)}
        aria-pressed={activa === null}
        className={cn(
          "px-4 py-2 rounded-full text-sm font-medium transition-colors",
          activa === null
            ? "bg-brand-brick text-brand-surface"
            : "bg-brand-surface text-brand-ink border border-brand-line hover:border-brand-wood"
        )}
      >
        Todas
      </button>
      {categorias.map((cat) => (
        <button
          key={cat.id}
          type="button"
          onClick={() => onChange(cat.id)}
          aria-pressed={activa === cat.id}
          className={cn(
            "px-4 py-2 rounded-full text-sm font-medium transition-colors",
            activa === cat.id
              ? "bg-brand-brick text-brand-surface"
              : "bg-brand-surface text-brand-ink border border-brand-line hover:border-brand-wood"
          )}
        >
          {cat.nombre}
        </button>
      ))}
    </div>
  );
}
