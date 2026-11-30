import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowRight, CalendarDays, ChevronLeft, ChevronRight, Pause, Play, Plus, Check, Sparkles, Flame, Utensils } from "lucide-react";
import { Link } from "react-router-dom";
import { formatearPrecio } from "@/utils/formatters";
import { imagenResponsiva } from "@/utils/imagenes";
import { Button } from "@/components/ui/Button";
import { ImagenProducto } from "@/components/ui/ImagenProducto";
import { FondoCerros } from "./FondoCerros";
import { PlacaSede } from "./PlacaSede";
import "./carta-hero.css";

const INTERVALO_MS = 6000;
const MAXIMO_DESTACADOS = 3; // un tríptico: recomendado de hoy, más vendidos y, si faltan, otros platos con foto
const PLATOS_POR_TRIPTICO = 3;
const MAXIMO_DIAPOSITIVAS = 6;

/**
 * Platos de la diapositiva (hasta 3, todos con foto): primero el recomendado de hoy, luego los «Más vendido» y, para
 * llegar a 3, otros platos de la sede activos y no agotados. Si en toda la sede hay menos de 3, se muestran los que haya.
 */
export function armarDestacados(recomendado, categorias) {
  const platos = categorias.flatMap((c) => c.platillos || []).filter((p) => p.imagen_url);
  const slides = [];
  const vistos = new Set();
  const agregar = (platillo, tipo) => {
    if (slides.length >= MAXIMO_DESTACADOS || vistos.has(platillo.id)) return;
    vistos.add(platillo.id);
    slides.push({ platillo, tipo });
  };
  if (recomendado?.imagen_url) agregar(recomendado, "recomendado");
  platos.filter((p) => (p.etiquetas || []).includes("MAS_VENDIDO")).forEach((p) => agregar(p, "mas-vendido"));
  platos.filter((p) => p.activo !== false && p.disponible !== false).forEach((p) => agregar(p, "otro"));
  return slides;
}

/**
 * El recomendado de hoy sin foto no cabe en el tríptico (que solo muestra platos con foto): se dibuja como sección
 * «Recomendado de hoy» al inicio de la carta, para que nunca desaparezca (HU-14).
 */
export function recomendadoSinFoto(recomendado) {
  return Boolean(recomendado) && !recomendado.imagen_url;
}

function prefiereMenosMovimiento() {
  return typeof window !== "undefined" && Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
}

function useEsMovil() {
  const consulta = "(max-width: 767px)";
  const [movil, setMovil] = useState(() => typeof window !== "undefined" && Boolean(window.matchMedia?.(consulta).matches));
  useEffect(() => {
    const lista = window.matchMedia?.(consulta);
    if (!lista) return undefined;
    const alCambiar = (e) => setMovil(e.matches);
    lista.addEventListener("change", alCambiar);
    return () => lista.removeEventListener("change", alCambiar);
  }, []);
  return movil;
}

/** Placa oscura semitransparente con etiqueta, nombre, precio y Agregar (contraste AA sobre cualquier foto). */
function PlacaPlato({ slide, onAgregar, className }) {
  const { platillo, tipo } = slide;
  const [agregado, setAgregado] = useState(false);
  const disponible = platillo.disponible !== false;
  const esRecomendado = tipo === "recomendado";
  const Icono = esRecomendado ? Sparkles : tipo === "otro" ? Utensils : Flame;

  const agregar = () => {
    onAgregar(platillo);
    setAgregado(true);
    window.setTimeout(() => setAgregado(false), 900);
  };

  return (
    <div className={`rounded-xl bg-brand-ink/80 p-3 text-brand-cream shadow-elevated backdrop-blur-sm sm:p-4 ${className ?? ""}`}>
      <h2 className="mb-2 inline-flex w-fit items-center gap-1.5 rounded-full bg-brand-gold px-3 py-1 text-xs font-bold uppercase tracking-wider text-brand-ink">
        <Icono className="h-3.5 w-3.5" aria-hidden="true" />
        {esRecomendado ? "Recomendado de hoy" : tipo === "otro" ? "De nuestra carta" : "Más vendido"}
      </h2>
      <p className="line-clamp-2 font-display text-xl font-extrabold leading-tight lg:text-2xl">{platillo.nombre}</p>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
        <span className="font-display text-xl font-bold text-brand-gold">{formatearPrecio(platillo.precio)}</span>
        {disponible ? (
          <Button variant="gold" size="sm" onClick={agregar} aria-label={`Agregar ${platillo.nombre} al carrito`}>
            {agregado ? <Check className="h-4 w-4" aria-hidden="true" /> : <Plus className="h-4 w-4" aria-hidden="true" />}
            {agregado ? "Agregado" : "Agregar"}
          </Button>
        ) : (
          <span className="rounded-md border border-brand-cream/60 px-3 py-1.5 text-sm font-bold">Agotado</span>
        )}
      </div>
    </div>
  );
}

/** Un panel cuadrado del tríptico (escritorio y tablet) o la tarjeta única del celular (foto 4:3 y placa debajo). */
function PanelPlato({ slide, onAgregar, movil }) {
  const { platillo, tipo } = slide;
  const atributo =
    tipo === "recomendado" ? { "data-recomendado-del-dia": true } : tipo === "mas-vendido" ? { "data-mas-vendido-destacado": true } : { "data-plato-carta": true };
  if (movil) {
    return (
      <div {...atributo} className="flex h-full w-full flex-col overflow-hidden rounded-2xl bg-brand-ink/85">
        <ImagenProducto url={platillo.imagen_url} alt={platillo.nombre} ancho={720} proporcion="4/3" forzarCover className="shrink-0" />
        <PlacaPlato slide={slide} onAgregar={onAgregar} className="flex flex-1 flex-col justify-center rounded-none bg-transparent shadow-none" />
      </div>
    );
  }
  return (
    <div {...atributo} className="relative aspect-square w-[calc((100%-1.5rem)/3)] shrink-0 overflow-hidden rounded-2xl shadow-elevated">
      <ImagenProducto url={platillo.imagen_url} alt={platillo.nombre} ancho={720} proporcion={null} forzarCover className="absolute inset-0" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-brand-ink/50 to-transparent" />
      <PlacaPlato slide={slide} onAgregar={onAgregar} className="absolute inset-x-2 bottom-2" />
    </div>
  );
}

/** Fondo de la diapositiva de platos: la primera foto de la galería desenfocada con velo cálido oscuro, o un degradado de marca. */
function FondoPlatos({ foto }) {
  const imagen = foto ? imagenResponsiva(foto.url, 1600) : null;
  return (
    <div className="absolute inset-0 overflow-hidden bg-gradient-to-b from-[#2E1C12] via-[#4a2616] to-[#7a3a1a]" aria-hidden="true">
      {imagen && (
        <img src={imagen.src} srcSet={imagen.srcSet} alt="" loading="lazy" className="absolute inset-0 h-full w-full scale-110 object-cover object-center blur-sm" />
      )}
      {imagen && <div className="absolute inset-0 bg-[#2E1C12]/70" />}
    </div>
  );
}

function SlidePlatos({ grupo, activo, onAgregar, movil, etiqueta, fondo }) {
  return (
    <div
      role="group"
      aria-roledescription="diapositiva"
      aria-label={etiqueta}
      {...(activo ? {} : { inert: "" })}
      className="carta-hero-platos relative flex h-full w-full shrink-0 items-center justify-center gap-3 overflow-hidden p-3 sm:p-4"
    >
      <FondoPlatos foto={fondo} />
      {grupo.map((slide) => (
        <PanelPlato key={slide.platillo.id} slide={slide} onAgregar={onAgregar} movil={movil} />
      ))}
    </div>
  );
}

/** Diapositiva a ancho completo: una foto de la galería (cover, centrada) o, sin fotos, el paisaje de cerros. */
function SlideSede({ diapositiva, activo, etiqueta }) {
  const { tipo, foto, primera } = diapositiva;
  const imagen = foto ? imagenResponsiva(foto.url, 1600) : null;
  return (
    <div
      role="group"
      aria-roledescription="diapositiva"
      aria-label={etiqueta}
      {...(activo ? {} : { inert: "" })}
      className="relative h-full w-full shrink-0 overflow-hidden"
    >
      {tipo === "foto" ? (
        <img
          src={imagen.src}
          srcSet={imagen.srcSet}
          alt=""
          loading={primera ? "eager" : "lazy"}
          className="carta-hero-foto absolute inset-0 h-full w-full object-cover"
          {...(primera ? { "data-portada-sede": true } : {})}
        />
      ) : (
        <FondoCerros parallax />
      )}
    </div>
  );
}

/**
 * Cabecera de la carta, tipo carrusel y de borde a borde. Cada foto de la galería de la sede es una diapositiva a
 * ancho completo con la presentación y los datos de la sede; sin fotos, el paisaje de cerros andinos.
 * Después, una diapositiva con hasta 3 platos con foto (recomendado, más vendidos y otros de la sede), sobre la primera foto desenfocada: tríptico de cuadros iguales en
 * escritorio y tablet (los que haya, centrados y sin estirarse), un plato por diapositiva en celular. Máximo 6
 * diapositivas. Flechas, puntos, pausa, teclado y deslizar con el dedo; avanza sola cada 6 s y se detiene con el
 * mouse o el foco. Con `prefers-reduced-motion` no se mueve sola, ni anima, ni hace parallax.
 */
export function CartaHero({ sede, destacados = [], onAgregar }) {
  const movil = useEsMovil();
  const fotos = sede?.portadas ?? (sede?.portada_url ? [{ id: "portada", url: sede.portada_url }] : []);
  const gruposPlatos = movil ? destacados.map((d) => [d]) : destacados.length ? [destacados] : [];
  const fotosVisibles = fotos.slice(0, Math.max(1, MAXIMO_DIAPOSITIVAS - gruposPlatos.length));
  const diapositivas = [
    ...(fotosVisibles.length
      ? fotosVisibles.map((foto, i) => ({ tipo: "foto", foto, primera: i === 0, clave: `foto-${foto.id}` }))
      : [{ tipo: "cerros", primera: true, clave: "cerros" }]),
    ...gruposPlatos.map((grupo) => ({ tipo: "platos", grupo, clave: `platos-${grupo[0].platillo.id}` })),
  ];
  const total = diapositivas.length;

  const [indice, setIndice] = useState(0);
  const [encima, setEncima] = useState(false);
  const [enfocado, setEnfocado] = useState(false);
  const [pausado, setPausado] = useState(false);
  const [reducido] = useState(prefiereMenosMovimiento);
  const toque = useRef(null);
  const mostrarPortada = diapositivas[indice]?.tipo !== "platos";


  const ir = useCallback((n) => setIndice(((n % total) + total) % total), [total]);

  useEffect(() => {
    if (indice >= total) setIndice(0);
  }, [indice, total]);

  useEffect(() => {
    if (total < 2 || reducido || pausado || encima || enfocado) return undefined;
    const id = window.setInterval(() => setIndice((i) => (i + 1) % total), INTERVALO_MS);
    return () => window.clearInterval(id);
  }, [total, reducido, pausado, encima, enfocado]);

  const automatico = total > 1 && !reducido && !pausado && !encima && !enfocado;

  const etiquetaDe = (d, i) => {
    if (d.tipo === "platos") return movil ? d.grupo[0].platillo.nombre : "Platos destacados";
    if (d.tipo === "cerros") return sede?.nombre ? `Sede ${sede.nombre}` : "Sede";
    return `Foto ${i + 1} de ${fotosVisibles.length} de la sede`;
  };

  return (
    <div
      role="region"
      aria-roledescription="carrusel"
      aria-label={total > 1 ? "Cabecera de la sede y platos destacados" : "Cabecera de la sede"}
      data-cabecera-carrusel
      id="portada"
      tabIndex={-1}
      className="carta-hero touch-pan-y"
      onMouseEnter={() => setEncima(true)}
      onMouseLeave={() => setEncima(false)}
      onTouchStart={(e) => {
        toque.current = e.touches[0].clientX;
      }}
      onTouchEnd={(e) => {
        if (toque.current === null) return;
        const dx = e.changedTouches[0].clientX - toque.current;
        toque.current = null;
        if (Math.abs(dx) > 40) ir(dx < 0 ? indice + 1 : indice - 1);
      }}
      onFocus={(e) => {
        if (e.target !== e.currentTarget) setEnfocado(true);
      }}
      onBlur={(e) => {
        if (e.relatedTarget === e.currentTarget || !e.currentTarget.contains(e.relatedTarget)) setEnfocado(false);
      }}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") ir(indice - 1);
        if (e.key === "ArrowRight") ir(indice + 1);
      }}
    >
      <div className="carta-hero-escena" data-tiene-fotos={fotosVisibles.length > 0 || undefined}>
        <div
          className="carta-hero-pista flex transition-transform duration-500 ease-out motion-reduce:transition-none"
          style={{ transform: `translateX(-${indice * 100}%)` }}
          aria-live={automatico ? "off" : "polite"}
        >
          {diapositivas.map((d, i) =>
            d.tipo === "platos" ? (
              <SlidePlatos key={d.clave} grupo={d.grupo} activo={indice === i} onAgregar={onAgregar} movil={movil} etiqueta={etiquetaDe(d, i)} fondo={fotos[0]} />
            ) : (
              <SlideSede key={d.clave} diapositiva={d} activo={indice === i} etiqueta={etiquetaDe(d, i)} />
            )
          )}
        </div>
        {mostrarPortada && (
          <>
            <div className="carta-hero-velo" aria-hidden="true" />
            <div className="carta-hero-tela carta-hero-tela-arriba" aria-hidden="true" />
            <div className="carta-hero-tela carta-hero-tela-abajo" aria-hidden="true" />
          </>
        )}
        <div className={mostrarPortada ? "carta-hero-copia" : "carta-hero-copia invisible"} aria-hidden={!mostrarPortada}>
          <p className="carta-hero-etiqueta">Sabores de nuestra tierra</p>
          <h1>Raíz Andina</h1>
          <p className="carta-hero-subtitulo">Cocina Ayacuchana</p>
          <p className="carta-hero-descripcion">
            Disfruta de la auténtica gastronomía ayacuchana con ingredientes de nuestra tierra, tradición y un servicio de calidad.
          </p>
          <div className="carta-hero-acciones">
            <Link to="/#carta" className="carta-hero-accion carta-hero-accion-primaria">
              <Utensils size={20} aria-hidden="true" /> Ver nuestra Carta <ArrowRight size={17} aria-hidden="true" />
            </Link>
            <Link to="/reservas" className="carta-hero-accion carta-hero-accion-secundaria">
              <CalendarDays size={20} aria-hidden="true" /> Reservar Mesa
            </Link>
          </div>
          <PlacaSede sede={sede} />
        </div>

        {total > 1 && (
          <>
            <button
              type="button"
              onClick={() => ir(indice - 1)}
              aria-label="Diapositiva anterior"
              className="carta-hero-flecha carta-hero-anterior"
            >
              <ChevronLeft className="h-5 w-5" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => ir(indice + 1)}
              aria-label="Diapositiva siguiente"
              className="carta-hero-flecha carta-hero-siguiente"
            >
              <ChevronRight className="h-5 w-5" aria-hidden="true" />
            </button>
            <div className="carta-hero-controles">
              {diapositivas.map((d, i) => (
                <button
                  key={d.clave}
                  type="button"
                  onClick={() => ir(i)}
                  aria-label={`Ir a la diapositiva ${i + 1} de ${total}: ${etiquetaDe(d, i)}`}
                  aria-current={i === indice ? "true" : undefined}
                  className="carta-hero-punto"
                >
                  <span aria-hidden="true" />
                </button>
              ))}
              {!reducido && (
                <button
                  type="button"
                  onClick={() => setPausado((p) => !p)}
                  aria-label={pausado ? "Reanudar avance automático" : "Pausar avance automático"}
                  aria-pressed={pausado}
                  className="carta-hero-pausa"
                >
                  {pausado ? <Play className="h-4 w-4" aria-hidden="true" /> : <Pause className="h-4 w-4" aria-hidden="true" />}
                </button>
              )}
            </div>
          </>
        )}
        {mostrarPortada && (
          <svg className="carta-hero-montanas" viewBox="0 0 380 110" aria-hidden="true">
            <path d="m0 103 77-31 41 8 74-58 66 46 43-18 79 47v13H0Z" fill="#8e3f24" />
            <path d="m38 97 39-25 17 13 24-5 74-58 66 46 15-5-57-21-33 32 15-29-63 47 24-28-72 35 18-15Z" fill="#e59149" />
            <path d="m205 32 52 37 44-19 79 47-73-35 8 17-24-16-30 15Z" fill="#bb5d33" />
          </svg>
        )}
      </div>
      <div className="carta-hero-cierre">
        <svg className="carta-hero-ola" viewBox="0 0 1440 40" preserveAspectRatio="none" aria-hidden="true">
          <path d="M0 28C276-12 394 46 648 37s404-48 617-28l175 22v9H0Z" fill="currentColor" />
          <path d="M0 28C276-12 394 46 648 37s404-48 617-28l175 22" fill="none" stroke="#e78c49" strokeWidth="2" vectorEffect="non-scaling-stroke" />
        </svg>
        <Link to="/#carta" className="carta-hero-bajar" aria-label="Bajar a la carta">
          <ArrowDown size={22} aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
}
