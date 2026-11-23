import { TarjetaPlatillo } from "./TarjetaPlatillo";

/** Una categoría de la carta con su grilla de productos (RF-MEN-01). */
export function SeccionCategoria({ categoria, onAgregar, opiniones }) {
  return (
    <section className="mb-14 last:mb-0">
      <div className="mb-6">
        <h2 className="section-title font-display text-2xl font-bold text-brand-ink">
          {categoria.nombre}
        </h2>
        {categoria.descripcion && (
          <p className="text-brand-muted text-sm mt-1">{categoria.descripcion}</p>
        )}
      </div>
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {categoria.platillos.map((platillo, index) => (
          <TarjetaPlatillo
            key={platillo.id}
            platillo={platillo}
            index={index}
            showAdd={Boolean(onAgregar)}
            onAgregar={onAgregar}
            opiniones={opiniones}
          />
        ))}
      </div>
    </section>
  );
}
