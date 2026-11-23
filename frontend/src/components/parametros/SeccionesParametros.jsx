import { useRef } from "react";
import { Link } from "react-router-dom";
import { Bell, CalendarClock, CreditCard, Info, Package, Pencil, Settings, Star } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Spinner";
import { formatearValorParametro, resaltarCoincidencias, textoModificado } from "@/utils/parametros";

const ICONOS = { pedidos: Package, pagos: CreditCard, reservas: CalendarClock, espera: Bell, fidelizacion: Star, otros: Settings };

export const idPestanaGrupo = (grupo) => `parametros-pestana-${grupo}`.replaceAll(" ", "-");
export const idPanelGrupo = "parametros-panel";
export const idTituloGrupo = (icono) => `parametros-${icono}`;

/** Texto con la coincidencia de la búsqueda resaltada (marca con fondo claro y texto oscuro: contraste AA). */
export function Resaltado({ texto, busqueda }) {
  if (!busqueda) return texto;
  return resaltarCoincidencias(texto, busqueda).map((tramo, i) =>
    tramo.coincide
      ? <mark key={i} data-coincidencia className="rounded bg-brand-gold px-0.5 text-brand-ink">{tramo.texto}</mark>
      : <span key={i}>{tramo.texto}</span>
  );
}

/**
 * Fila compacta: a la izquierda nombre y descripción (2 líneas como máximo; completa en «Ver detalle») y la etiqueta
 * «Modificado…» en una línea pequeña; a la derecha el valor y «Editar» lado a lado.
 */
export function FilaParametro({ parametro: p, nombreSede, onEditar, soloLectura = false, resaltada = false, busqueda = "" }) {
  const modificado = textoModificado(p);
  return (
    <li
      data-parametro={p.clave}
      data-sede-id={p.sede_id ?? "global"}
      data-resaltada={resaltada ? "true" : undefined}
      className={
        "flex flex-col gap-2 px-4 py-3 transition-colors duration-700 sm:flex-row sm:items-center sm:justify-between sm:gap-4 " +
        (resaltada ? "bg-brand-success/15" : "bg-brand-surface")
      }
    >
      <div className="min-w-0 flex-1">
        <p className="text-base font-bold leading-snug text-brand-ink">
          <Resaltado texto={p.nombre} busqueda={busqueda} />
          {p.sede_id != null && <Badge variant="warning" className="ml-2 align-middle text-sm">Solo {nombreSede}</Badge>}
        </p>
        <p data-descripcion className="line-clamp-2 text-base leading-snug text-brand-muted">
          <Resaltado texto={p.descripcion} busqueda={busqueda} />
        </p>
        {modificado && <p data-modificado className="mt-1 text-sm font-semibold text-brand-ink">{modificado}</p>}
        <details className="text-base">
          <summary className="inline-flex min-h-8 cursor-pointer items-center font-semibold text-brand-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent">Ver detalle</summary>
          <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-brand-ink">
            <dt className="font-semibold text-brand-muted">Descripción</dt>
            <dd>{p.descripcion}</dd>
            <dt className="font-semibold text-brand-muted">Clave técnica</dt>
            <dd className="break-all font-mono text-sm">{p.clave}</dd>
            <dt className="font-semibold text-brand-muted">Referencia</dt>
            <dd>{p.referencia || "—"}</dd>
            <dt className="font-semibold text-brand-muted">Alcance</dt>
            <dd>{p.sede_id != null ? nombreSede : "Global"}</dd>
          </dl>
        </details>
      </div>
      <div className="flex shrink-0 items-center gap-3">
        <span data-valor className="rounded-lg border border-brand-line bg-brand-cream px-3 py-2 text-lg font-extrabold leading-none text-brand-ink">
          {formatearValorParametro(p)}
        </span>
        {!soloLectura && (
          <Button variant="outline" size="sm" className="text-base" onClick={() => onEditar(p)} aria-label={`Editar ${p.nombre}`}>
            <Pencil className="h-4 w-4" aria-hidden="true" /> Editar
          </Button>
        )}
      </div>
    </li>
  );
}

/**
 * Tarjeta de un grupo: título con ícono (recibe el foco al cambiar de pestaña), una línea que explica de qué trata y sus
 * filas en 1 o 2 columnas (`columnas`). `conTitulo` oculta el título cuando la pestaña ya lo muestra.
 */
export function SeccionParametros({ grupo, nombreDeSede, onEditar, idResaltado = null, columnas = 1, busqueda = "", tituloRef = null }) {
  const Icono = ICONOS[grupo.icono] || Settings;
  const soloLectura = grupo.id === "Fidelización";
  const titulo = idTituloGrupo(grupo.icono);
  return (
    <Card role="region" data-seccion={grupo.id} data-columnas={columnas} aria-labelledby={titulo} className="scroll-mt-44">
      <CardContent className="p-0">
        <header className="flex items-start gap-3 border-b border-brand-line p-4">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-brand-cream" aria-hidden="true">
            <Icono className="h-6 w-6 text-brand-accent" />
          </span>
          <div>
            <h3 id={titulo} ref={tituloRef} tabIndex={-1} className="font-display text-xl font-bold text-brand-ink focus:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent">{grupo.id}</h3>
            <p className="text-base text-brand-muted">{grupo.descripcion}</p>
          </div>
        </header>
        {soloLectura && (
          <div className="border-b border-brand-line p-4" data-aviso-fidelizacion>
            <Alert variant="info">
              <p className="flex items-center gap-2 font-semibold"><Info className="h-4 w-4" aria-hidden="true" /> Estos valores se administran en la pestaña Fidelización.</p>
              <Link
                to="/super-admin/fidelizacion"
                className="mt-2 inline-flex min-h-11 items-center rounded-[10px] bg-brand-accent px-4 text-base font-semibold text-brand-surface hover:bg-brand-accent-hover focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-offset-2"
              >
                Ir a Fidelización
              </Link>
            </Alert>
          </div>
        )}
        <ul className={"grid gap-px bg-brand-line " + (columnas === 2 ? "grid-cols-2" : "grid-cols-1")} data-lista-parametros>
          {grupo.parametros.map((p) => (
            <FilaParametro
              key={p.id} parametro={p} nombreSede={nombreDeSede(p.sede_id)} onEditar={onEditar} busqueda={busqueda}
              soloLectura={soloLectura || p.solo_lectura} resaltada={idResaltado === p.id}
            />
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

/**
 * Barra fija (sticky) con el buscador y, fuera de una búsqueda, las pestañas de grupos con su contador.
 * Flechas izquierda/derecha (y Inicio/Fin) cambian de pestaña; en pantallas angostas la barra se desplaza sin partir texto.
 */
export function BarraParametros({ busqueda, onBuscar, pestanas, activa, onElegir, deshabilitado = false }) {
  const refs = useRef({});
  const alTeclear = (evento, indice) => {
    const paso = { ArrowRight: 1, ArrowLeft: -1 }[evento.key];
    const destino = evento.key === "Home" ? 0 : evento.key === "End" ? pestanas.length - 1
      : paso ? (indice + paso + pestanas.length) % pestanas.length : null;
    if (destino === null) return;
    evento.preventDefault();
    onElegir(pestanas[destino].id);
    refs.current[pestanas[destino].id]?.focus();
  };
  return (
    <div data-barra-parametros className="sticky top-0 z-30 -mx-4 mb-4 bg-brand-cream px-4 pb-2 pt-2 shadow-[0_6px_8px_-6px_rgba(46,28,18,0.25)] sm:-mx-6 sm:px-6">
      <div className="md:max-w-md">
        <label htmlFor="parametros-buscar" className="mb-1 block text-base font-bold text-brand-ink">Buscar por nombre o descripción</label>
        <input
          id="parametros-buscar" type="search" value={busqueda} onChange={(e) => onBuscar(e.target.value)} disabled={deshabilitado}
          placeholder="Ej. delivery, reserva, minutos" autoComplete="off"
          className="flex min-h-12 w-full rounded-[10px] border border-brand-field bg-brand-surface px-3 py-2 text-base font-medium text-brand-ink placeholder:text-brand-muted focus:border-brand-accent focus:outline-none focus:ring-[3px] focus:ring-brand-accent disabled:cursor-not-allowed disabled:bg-brand-cream"
        />
      </div>
      {!busqueda.trim() && pestanas.length > 0 && (
        <div data-scroll-interno className="mt-2 overflow-x-auto [scrollbar-width:thin]">
          <div role="tablist" aria-label="Grupos de parámetros" className="flex w-max min-w-full gap-1 border-b border-brand-line">
            {pestanas.map((pestana, indice) => {
              const seleccionada = pestana.id === activa;
              return (
                <button
                  key={pestana.id}
                  ref={(el) => { refs.current[pestana.id] = el; }}
                  id={idPestanaGrupo(pestana.id)}
                  role="tab"
                  type="button"
                  aria-selected={seleccionada}
                  aria-controls={idPanelGrupo}
                  tabIndex={seleccionada ? 0 : -1}
                  onClick={() => onElegir(pestana.id)}
                  onKeyDown={(e) => alTeclear(e, indice)}
                  className={
                    "min-h-11 shrink-0 whitespace-nowrap rounded-t-lg border-b-4 px-4 text-base font-bold focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent " +
                    (seleccionada ? "border-brand-accent text-brand-ink" : "border-transparent text-brand-muted hover:text-brand-ink")
                  }
                >
                  {pestana.id} <span className="font-semibold">({pestana.cantidad})</span>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

function Bloque({ className = "" }) {
  return <div className={`animate-pulse rounded-xl bg-brand-line/60 ${className}`} aria-hidden="true" />;
}

export function EsqueletoParametros() {
  return (
    <div className="space-y-4" role="status" aria-live="polite" aria-busy="true" data-esqueleto-parametros>
      <span className="sr-only">Cargando parámetros...</span>
      <Bloque className="h-12" />
      {Array.from({ length: 3 }, (_, i) => <Bloque key={i} className="h-48" />)}
    </div>
  );
}
