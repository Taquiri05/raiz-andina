import { useState } from "react";
import { Plus, Check, Heart, ShoppingCart, Star } from "lucide-react";
import { formatearPrecio } from "@/utils/formatters";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { cn } from "@/lib/utils";
import { ETIQUETAS_PRODUCTO } from "./etiquetas";
import { CalificarEstrellas, PromedioEstrellas } from "./EstrellasPlatillo";
import { PlatilloSinFoto } from "./PlatilloSinFoto";
import { ImagenProducto } from "@/components/ui/ImagenProducto";

/**
 * Tarjeta de producto — la usa tanto la carta pública (Paso 9/10) como
 * /takeaway (heredado). `showAdd`/`onAgregar` siguen soportados por
 * compatibilidad con ese flujo; el carrito real al que se agrega lo decide
 * quien la usa (carritoStore acá, cartStore en /takeaway) — esta tarjeta
 * solo dispara el callback y muestra el feedback. No se activan si el
 * producto no está disponible (RF-MEN-02, RN-07): no tiene sentido dejar
 * agregar al carrito algo agotado.
 */
export function TarjetaPlatillo({ platillo, onAgregar, showAdd = false, index = 0, opiniones = null, catalogo = false, recomendado = false }) {
  const esFavorito = Boolean(opiniones?.favoritos.has(platillo.id));
  const puedeCalificar = Boolean(opiniones?.calificables.has(platillo.id));
  const disponible = platillo.disponible !== false;
  const [agregado, setAgregado] = useState(false);
  const IconoAgregar = catalogo ? ShoppingCart : Plus;

  const handleAgregar = () => {
    onAgregar(platillo);
    setAgregado(true);
    window.setTimeout(() => setAgregado(false), 900);
  };

  return (
    <Card
      data-animar-entrada
      data-disponible={disponible ? "true" : "false"}
      style={{ animationDelay: `${Math.min(index, 8) * 40}ms` }}
      className={cn(
        "overflow-hidden group transition duration-200 ease-out motion-reduce:transition-none",
        catalogo && "catalogo-tarjeta",
        disponible
          ? "hover:shadow-elevated motion-safe:hover:-translate-y-1 hover:border-brand-wood"
          : "border-dashed border-brand-line bg-brand-cream/30"
      )}
    >
      <div className={catalogo ? "catalogo-foto" : "p-2 pb-0"}>
        <ImagenProducto
          url={platillo.imagen_url}
          alt={platillo.nombre}
          ancho={catalogo ? 800 : 480}
          proporcion={catalogo ? "3/2" : "4/3"}
          forzarCover={catalogo}
          className="rounded-xl"
          hoverZoom
          fallback={<PlatilloSinFoto />}
        >
          {/* Velo cálido muy sutil: unifica el color de las fotos sin apagarlas */}
          {!catalogo && platillo.imagen_url && (
            <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-brand-gold/10 via-transparent to-brand-brick/10" />
          )}
          {/* Degradado suave abajo para que el precio se lea sobre cualquier foto */}
          {!catalogo && (
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-2/5 bg-gradient-to-t from-brand-ink/60 to-transparent" />
          )}

          <div className="absolute left-2 top-2 flex max-w-[calc(100%-3.5rem)] flex-wrap gap-1.5">
            {!disponible && <Badge variant="danger" className="shadow-card">Agotado</Badge>}
            {catalogo && recomendado && (
              <Badge className="catalogo-recomendado"><Star size={13} aria-hidden="true" /> Recomendado</Badge>
            )}
            {platillo.etiquetas?.length > 0 && (
              <ul className="flex flex-wrap gap-1.5" aria-label="Etiquetas del plato" data-etiquetas>
                {platillo.etiquetas.map((e) => (
                  <li key={e}>
                    <Badge variant={ETIQUETAS_PRODUCTO[e]?.variant} className="shadow-card" data-etiqueta={e}>
                      {ETIQUETAS_PRODUCTO[e]?.label || e}
                    </Badge>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {opiniones?.esCliente && (
            <button
              type="button"
              onClick={() => opiniones.alternarFavorito(platillo.id)}
              aria-pressed={esFavorito}
              aria-label={esFavorito ? `Quitar ${platillo.nombre} de mis favoritos` : `Guardar ${platillo.nombre} en mis favoritos`}
              data-favorito={esFavorito ? "true" : "false"}
              className="absolute right-0.5 top-0.5 flex h-11 w-11 items-center justify-center rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange"
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-surface shadow-card">
                <Heart className={esFavorito ? "h-5 w-5 fill-brand-error text-brand-error" : "h-5 w-5 text-brand-muted"} aria-hidden="true" />
              </span>
            </button>
          )}

          {!catalogo && (
            <span className="absolute bottom-2 right-2 rounded-lg bg-brand-ink/85 px-3 py-1 font-display text-lg font-bold text-brand-cream shadow-card" data-precio>
              {formatearPrecio(platillo.precio)}
            </span>
          )}
        </ImagenProducto>
      </div>
      <CardContent className={catalogo ? "catalogo-tarjeta-cuerpo" : "p-4 space-y-1.5"}>
        {catalogo ? (
          <div className="catalogo-tarjeta-titulo">
            <h3>{platillo.nombre}</h3>
            <span data-precio>{formatearPrecio(platillo.precio)}</span>
          </div>
        ) : (
          <h3 className="font-display text-xl font-extrabold leading-tight text-brand-brick sm:text-2xl">{platillo.nombre}</h3>
        )}
        <PromedioEstrellas promedio={platillo.calificacion_promedio} total={platillo.calificacion_total} />
        {opiniones?.esCliente &&
          (puedeCalificar ? (
            <CalificarEstrellas
              nombre={platillo.nombre}
              actual={opiniones.mias[String(platillo.id)]}
              onCalificar={(n) => opiniones.calificar(platillo.id, n)}
            />
          ) : (
            <p className="text-xs text-brand-muted" data-no-calificable>
              Podrás calificarlo cuando recibas un pedido con este plato.
            </p>
          ))}
        {platillo.descripcion && (
          <p className="text-sm text-brand-muted line-clamp-2">{platillo.descripcion}</p>
        )}
        {showAdd && onAgregar && disponible && (
          <Button
            variant={agregado ? "default" : "orange"}
            size="md"
            className={catalogo ? "catalogo-agregar" : "mt-2 w-full"}
            onClick={handleAgregar}
            aria-label="Agregar al carrito"
          >
            {agregado ? (
              <>
                <Check className="h-4 w-4 mr-1" />
                Agregado
              </>
            ) : (
              <>
                <IconoAgregar className="h-4 w-4 mr-1" aria-hidden="true" />
                {catalogo ? "Agregar" : "Agregar al carrito"}
              </>
            )}
          </Button>
        )}
      </CardContent>
    </Card>
  );
}
