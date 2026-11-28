import { useCallback, useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import { imagenResponsiva } from "@/utils/imagenes";

/** Desde esta proporción (ancho/alto) la foto se considera horizontal y se recorta con cover; por debajo se muestra completa. */
export const PROPORCION_HORIZONTAL = 1.2;

/**
 * Foto de producto que se acomoda sola a la imagen subida. El contenedor mantiene siempre el mismo tamaño
 * (`proporcion`, p. ej. "4/3"; o `null` para llenar el contenedor padre) y, al cargar la imagen, se mide su proporción
 * natural: horizontal → `object-cover` centrada; cuadrada o vertical → la foto COMPLETA (`object-contain`) sobre un
 * fondo cálido hecho con la misma foto ampliada y desenfocada, para que nunca se corte el producto. Mientras carga
 * muestra un fondo neutro (sin saltos de diseño). La transformación de Cloudinary solo optimiza peso y formato
 * (f_auto, q_auto, ancho): la forma de mostrarla la decide este componente.
 *
 * `forzarCover` muestra siempre la foto recortada y centrada (sin fondo desenfocado), p. ej. en el tríptico de la cabecera.
 * `children` se dibuja encima de la foto (etiquetas, precio, degradados); `fallback` se muestra si no hay URL.
 */
export function ImagenProducto({
  url,
  alt,
  ancho = 480,
  alto,
  proporcion = "4/3",
  className,
  imgClassName,
  containClassName = "object-center",
  forzarCover = false,
  hoverZoom = false,
  fallback = null,
  children,
}) {
  const imgRef = useRef(null);
  const [modo, setModo] = useState("cargando"); // cargando | cover | contain
  const [fallo, setFallo] = useState(false);
  const grande = imagenResponsiva(url, ancho);
  const pequena = imagenResponsiva(url, 64);

  const medir = useCallback(() => {
    const img = imgRef.current;
    if (!img || !img.naturalWidth || !img.naturalHeight) return;
    setModo(forzarCover || img.naturalWidth / img.naturalHeight >= PROPORCION_HORIZONTAL ? "cover" : "contain");
  }, [forzarCover]);

  useEffect(() => {
    setModo("cargando");
    setFallo(false);
    if (imgRef.current?.complete) medir(); // imagen ya en caché: onLoad pudo dispararse antes de montar
  }, [url, medir]);

  const estilo = proporcion ? { aspectRatio: proporcion.replace("/", " / ") } : undefined;

  return (
    <div
      className={cn("relative overflow-hidden bg-brand-cream", !proporcion && "h-full w-full", className)}
      style={estilo}
      data-imagen-producto={modo}
    >
      {url && !fallo ? (
        <>
          {modo === "contain" && (
            <>
              <img
                src={pequena.src}
                alt=""
                aria-hidden="true"
                className="absolute inset-0 h-full w-full scale-125 object-cover blur-2xl"
              />
              <div className="absolute inset-0 bg-brand-cream/35" aria-hidden="true" />
            </>
          )}
          <img
            ref={imgRef}
            src={grande.src}
            srcSet={grande.srcSet}
            alt={alt}
            width={alto ? ancho : undefined}
            height={alto}
            loading="lazy"
            onLoad={medir}
            onError={() => setFallo(true)}
            className={cn(
              "relative h-full w-full transition duration-500 ease-out motion-reduce:transition-none",
              modo === "contain" ? `object-contain ${containClassName}` : "object-cover object-center",
              modo === "cargando" && "opacity-0",
              hoverZoom && "motion-safe:group-hover:scale-[1.06]",
              imgClassName
            )}
          />
        </>
      ) : (
        fallback
      )}
      {children}
    </div>
  );
}
