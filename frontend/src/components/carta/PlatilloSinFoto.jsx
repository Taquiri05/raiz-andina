import { cn } from "@/lib/utils";

/**
 * Imagen de reemplazo cuando un plato no tiene foto: fondo cálido de la marca, cerros andinos propios en SVG y el
 * logo de Raíz Andina. Es decorativa (aria-hidden): el nombre del plato ya está en el texto de la tarjeta.
 */
export function PlatilloSinFoto({ className, compacto = false }) {
  return (
    <div
      aria-hidden="true"
      data-sin-foto
      className={cn("relative h-full w-full overflow-hidden bg-gradient-to-b from-brand-surface via-brand-cream to-[#e6c99a]", className)}
    >
      <div className="absolute right-[14%] top-[14%] h-8 w-8 rounded-full bg-brand-gold/70 blur-[1px]" />
      <svg className="absolute inset-x-0 bottom-0 h-[62%] w-full" viewBox="0 0 400 140" preserveAspectRatio="xMidYMax slice" focusable="false">
        <path fill="#d9b78a" d="M0 140V82l60-40 50 30 70-58 70 52 60-34 90 56v52z" />
        <path fill="#B9773A" opacity="0.85" d="M0 140V100c50-30 90-36 140-12s90 30 150 4 80-18 110 0v48z" />
        <path fill="#9C4A1E" opacity="0.9" d="M0 140v-22c60-22 120-24 190-8s130 6 210-14v44z" />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center pb-4">
        <img
          src="/brand/logo-116.png"
          alt=""
          width="116"
          height="116"
          className={cn("rounded-full ring-2 ring-brand-gold/80 ring-offset-2 ring-offset-brand-cream shadow-card", compacto ? "h-12 w-12" : "h-[68px] w-[68px]")}
        />
      </div>
    </div>
  );
}
