import { useRef } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, ChefHat, Clock3, CreditCard, Database, Gift, Hourglass, Info, Pencil, Search, Settings, Truck, Users, X } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Spinner";
import { GRUPOS_PARAMETROS, formatearValorParametro, parametroSoloLectura, resaltarCoincidencias, textoModificado } from "@/utils/parametros";

const ICONOS = { pedidos: Truck, pagos: CreditCard, reservas: CalendarClock, espera: Users, fidelizacion: Gift, otros: Settings };
const ASPECTO = {
  costo_delivery_fijo: { Icono: Database, tono: "ambar" },
  pedido_alerta_min: { Icono: Clock3, tono: "violeta" },
  pedido_incremento_min_por_cola: { Icono: Hourglass, tono: "azul" },
  tiempo_delivery_min: { Icono: Truck, tono: "verde" },
  tiempo_prep_promedio_min: { Icono: ChefHat, tono: "terracota" },
};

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
  const grupo = GRUPOS_PARAMETROS.find(({ id }) => id === p.grupo);
  const { Icono, tono } = ASPECTO[p.clave] || { Icono: ICONOS[grupo?.icono] || Settings, tono: "ambar" };
  return (
    <li
      data-parametro={p.clave}
      data-sede-id={p.sede_id ?? "global"}
      data-resaltada={resaltada ? "true" : undefined}
      data-tono={tono}
      className={
        "parametros-fila " + (resaltada ? "bg-brand-success/15" : "bg-brand-surface")
      }
    >
      <span className="parametros-emblema" aria-hidden="true"><Icono /></span>
      <div className="parametros-fila-texto min-w-0 flex-1">
        <p className="text-base font-bold leading-snug text-brand-ink">
          <Resaltado texto={p.nombre} busqueda={busqueda} />
          {p.sede_id != null && <Badge variant="warning" className="ml-2 align-middle text-sm">Solo {nombreSede}</Badge>}
        </p>
        <p data-descripcion className="line-clamp-2 text-base leading-snug text-brand-muted">
          <Resaltado texto={p.descripcion} busqueda={busqueda} />
        </p>
        {modificado && <p data-modificado className="mt-1 text-sm font-semibold text-brand-ink">{modificado}</p>}
        <details className="text-base">
          <summary className="parametros-detalle">Ver detalle</summary>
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
      <div className="parametros-fila-acciones">
        <span data-valor className="parametros-fila-valor">
          {formatearValorParametro(p)}
        </span>
        {!soloLectura && (
          <Button variant="outline" size="sm" className="parametros-editar" onClick={() => onEditar(p)} aria-label={`Editar ${p.nombre}`}>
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
  const soloLectura = parametroSoloLectura({ grupo: grupo.id });
  const titulo = idTituloGrupo(grupo.icono);
  return (
    <Card role="region" data-seccion={grupo.id} data-columnas={columnas} aria-labelledby={titulo} className="parametros-grupo">
      <CardContent className="p-0">
        <header className="parametros-grupo-cabecera">
          <span className="parametros-emblema" aria-hidden="true">
            <Icono />
          </span>
          <div className="min-w-0">
            <h3 id={titulo} ref={tituloRef} tabIndex={-1} className="font-display text-xl font-bold text-brand-ink focus:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent">{grupo.id}</h3>
            <p className="text-base text-brand-muted">{grupo.descripcion}</p>
          </div>
          <Icono className="parametros-grupo-ilustracion" aria-hidden="true" />
        </header>
        {soloLectura && (
          <div className="border-b border-brand-line p-4" data-aviso-fidelizacion>
            <Alert variant="info">
              <p className="flex items-center gap-2 font-semibold"><Info className="h-4 w-4" aria-hidden="true" /> Estos valores se administran en la pestaña Fidelización.</p>
              <Link
                to="/super-admin/fidelizacion"
                className="parametros-ir-fidelizacion mt-2 inline-flex min-h-11 items-center rounded-[10px] bg-brand-accent px-4 text-base font-semibold text-brand-surface hover:bg-brand-accent-hover focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-offset-2"
              >
                Ir a Fidelización
              </Link>
            </Alert>
          </div>
        )}
        <ul className={"parametros-lista grid " + (columnas === 2 ? "grid-cols-2" : "grid-cols-1")} data-lista-parametros>
          {grupo.parametros.map((p) => (
            <FilaParametro
              key={p.id} parametro={p} nombreSede={nombreDeSede(p.sede_id)} onEditar={onEditar} busqueda={busqueda}
              soloLectura={soloLectura || parametroSoloLectura(p)} resaltada={idResaltado === p.id}
            />
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

/**
 * Barra fija (sticky) con el buscador y, fuera de una búsqueda, las pestañas de grupos con su contador.
 * Flechas izquierda/derecha (e Inicio/Fin) cambian de pestaña; las categorías se ajustan en varias filas.
 */
export function BarraParametros({ busqueda, onBuscar, pestanas, activa, onElegir, deshabilitado = false }) {
  const refs = useRef({});
  const buscador = useRef(null);
  const alTeclear = (evento, indice) => {
    const paso = { ArrowRight: 1, ArrowLeft: -1 }[evento.key];
    const destino = evento.key === "Home" ? 0 : evento.key === "End" ? pestanas.length - 1
      : paso ? (indice + paso + pestanas.length) % pestanas.length : null;
    if (destino === null) return;
    evento.preventDefault();
    onElegir(pestanas[destino].id, { enfocarContenido: false });
    refs.current[pestanas[destino].id]?.focus();
  };
  return (
    <div data-barra-parametros className="parametros-barra">
      <div className="parametros-busqueda">
        <div className="min-w-0">
          <label htmlFor="parametros-buscar" className="mb-1 block text-sm font-bold text-brand-ink">Buscar por nombre o descripción</label>
          <div className="relative">
            <Search className="parametros-busqueda-icono" aria-hidden="true" />
            <Input
              ref={buscador} id="parametros-buscar" type="search" value={busqueda} onChange={(e) => onBuscar(e.target.value)} disabled={deshabilitado}
              placeholder="Ej. delivery, reserva, minutos" autoComplete="off" className="pl-10 text-base"
            />
          </div>
        </div>
        {busqueda && (
          <Button type="button" variant="outline" className="parametros-limpiar" onClick={() => {
            onBuscar("");
            buscador.current?.focus();
          }}>
            <X className="h-4 w-4" aria-hidden="true" /> Limpiar búsqueda
          </Button>
        )}
      </div>
      {!busqueda.trim() && pestanas.length > 0 && (
        <div role="tablist" aria-label="Grupos de parámetros" className="parametros-pestanas">
          {pestanas.map((pestana, indice) => {
            const seleccionada = pestana.id === activa;
            const grupo = GRUPOS_PARAMETROS.find(({ id }) => id === pestana.id);
            const Icono = ICONOS[grupo?.icono] || Settings;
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
                className="parametros-pestana"
              >
                {pestana.id} <span className="font-semibold">({pestana.cantidad})</span><Icono aria-hidden="true" />
              </button>
            );
          })}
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
