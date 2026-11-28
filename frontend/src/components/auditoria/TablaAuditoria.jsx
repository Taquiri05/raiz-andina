import { Fragment, useId, useState } from "react";
import { Activity, ArrowDown, CirclePlus, Download, Eye, EyeOff, Info, LogIn, Pencil, RefreshCw, RotateCcw, Trash2 } from "lucide-react";
import { DetalleAuditoria } from "@/components/auditoria/DetalleAuditoria";
import { accionAuditoria, recursoLegible, resumenAuditoria, sedeDeFila } from "@/utils/auditoria";
import { formatearFechaHora12ConSegundos } from "@/utils/fechaHora";

export const AYUDA_SEDE = "Sede a la que pertenece lo que se modificó. «Global» si no depende de una sede.";

// En tarjetas (menos de 768 px) cada celda lleva su rótulo delante.
const ROTULO = "max-md:flex max-md:gap-2 max-md:before:w-20 max-md:before:shrink-0 max-md:before:font-semibold max-md:before:text-brand-muted max-md:before:content-[attr(data-label)]";
const ENCABEZADO = "whitespace-nowrap px-3 py-3 align-bottom text-sm font-bold uppercase tracking-wide";
const ICONOS_ACCION = { CREAR: CirclePlus, EDITAR: Pencil, ELIMINAR: Trash2, LOGIN: LogIn, EXPORTAR: Download, REEMBOLSAR: RotateCcw, CAMBIAR_ESTADO: RefreshCw };

/** Título «Sede (del recurso)» en una línea, con un botón de información que abre una nota breve. */
export function EncabezadoSede({ abiertaInicial = false }) {
  const [abierta, setAbierta] = useState(abiertaInicial);
  const id = useId().replaceAll(":", "");
  return (
    <span className="relative inline-flex items-center gap-1">
      Sede (del recurso)
      <button
        type="button" aria-label="¿Qué significa la sede del recurso?" aria-expanded={abierta} aria-controls={`${id}-ayuda`}
        onClick={() => setAbierta((v) => !v)} onKeyDown={(e) => { if (e.key === "Escape") setAbierta(false); }}
        className="flex h-11 w-11 items-center justify-center rounded-full text-brand-accent hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent"
      >
        <Info className="h-5 w-5" aria-hidden="true" />
      </button>
      {abierta && (
        <span id={`${id}-ayuda`} role="note" data-ayuda-sede className="absolute left-0 top-full z-30 mt-1 w-64 whitespace-normal rounded-lg border border-brand-line bg-brand-surface p-3 text-base font-normal normal-case tracking-normal text-brand-ink shadow-elevated">
          {AYUDA_SEDE}
        </span>
      )}
    </span>
  );
}

/** Fecha en dos líneas fijas (fecha y hora de Lima) en la tabla; en tarjeta, en una sola. */
function Fecha({ valor }) {
  const [fecha, hora] = formatearFechaHora12ConSegundos(valor).split(", ");
  return (
    <>
      <span className="block max-md:inline">{fecha}</span>
      {hora && <span className="block text-sm text-brand-muted max-md:ml-1 max-md:inline max-md:text-base">{hora}</span>}
    </>
  );
}

/**
 * Tabla de eventos con columnas de ancho definido (se desplaza dentro de su contenedor si no cabe) que en menos de 768 px
 * pasa a tarjetas apiladas por evento. Acción con etiqueta, recurso con nombre y detalle plegable.
 */
export function TablaAuditoria({ items, sedes = [], expandido = null, onAlternar, ayudaSedeAbierta = false, mensajeVacio = "No hay eventos para estos filtros." }) {
  const contexto = { sedes };
  return (
    <table className="auditoria-tabla w-full table-fixed text-left text-base max-md:block" role="table">
      <caption className="sr-only">Registro de auditoría</caption>
      <colgroup className="max-md:hidden">
        <col className="w-[8.5rem]" />
        <col className="w-[15rem]" />
        <col className="w-[13rem]" />
        <col />
        <col className="w-[11rem]" />
        <col className="w-[8rem]" />
        <col className="w-[9rem]" />
      </colgroup>
      <thead className="bg-brand-table text-brand-muted max-md:hidden">
        <tr>
          <th scope="col" className={ENCABEZADO} aria-sort="descending">Fecha (Lima)<ArrowDown aria-hidden="true" className="auditoria-orden-icono" /></th>
          <th scope="col" className={ENCABEZADO}>Usuario</th>
          <th scope="col" className={ENCABEZADO}>Acción</th>
          <th scope="col" className={ENCABEZADO}>Recurso</th>
          <th scope="col" className={ENCABEZADO + " overflow-visible"}><EncabezadoSede abiertaInicial={ayudaSedeAbierta} /></th>
          <th scope="col" className={ENCABEZADO}>IP</th>
          <th scope="col" className={ENCABEZADO}><span className="sr-only">Detalle</span></th>
        </tr>
      </thead>
      <tbody className="max-md:block max-md:space-y-3 max-md:p-3">
        {items.map((fila) => {
          const accion = accionAuditoria(fila.accion);
          const AccionIcono = ICONOS_ACCION[fila.accion] || Activity;
          const resumen = resumenAuditoria(fila, contexto);
          const abierto = expandido === fila.id;
          return (
            <Fragment key={fila.id}>
              <tr data-auditoria-id={fila.id} className="border-t border-brand-line align-top max-md:block max-md:space-y-1 max-md:rounded-[10px] max-md:border max-md:border-brand-line max-md:p-3">
                <td data-label="Fecha" className={"whitespace-nowrap px-3 py-3 tabular-nums md:align-top " + ROTULO}><span className="max-md:block"><Fecha valor={fila.created_at} /></span></td>
                <td data-label="Usuario" className={"min-w-0 px-3 py-3 " + ROTULO}>
                  <span className="min-w-0 max-md:flex-1">
                    <span className="block truncate font-semibold text-brand-ink max-md:whitespace-normal" title={fila.usuario.nombre}>{fila.usuario.nombre}</span>
                    <span className="block truncate text-sm text-brand-muted max-md:whitespace-normal max-md:[overflow-wrap:anywhere]" title={fila.usuario.email}>{fila.usuario.email}</span>
                  </span>
                </td>
                <td data-label="Acción" className={"px-3 py-3 " + ROTULO}>
                  <span className="min-w-0">
                    <span data-accion={fila.accion} className={"auditoria-accion inline-flex rounded-md border px-2 py-1 text-base font-semibold " + accion.clase}>{accion.texto}<AccionIcono aria-hidden="true" /></span>
                    {resumen && <span data-resumen className="mt-1 block break-words text-sm text-brand-muted">{resumen}</span>}
                  </span>
                </td>
                <td data-label="Recurso" data-testid="auditoria-entidad" className={"break-words px-3 py-3 " + ROTULO}><span className="min-w-0">{recursoLegible(fila)}</span></td>
                <td data-label="Sede" className={"px-3 py-3 " + ROTULO}><span className="min-w-0">{sedeDeFila(fila)}</span></td>
                <td className="px-3 py-3 text-sm font-normal text-brand-muted max-md:hidden" data-ip>{fila.ip ?? "—"}</td>
                <td className="px-3 py-1 md:py-2 max-md:pt-2">
                  <button
                    type="button" aria-expanded={abierto} aria-controls={`detalle-${fila.id}`} onClick={() => onAlternar(fila.id)}
                    className="auditoria-detalle-boton inline-flex min-h-11 items-center whitespace-nowrap rounded-[10px] px-3 text-base font-semibold text-brand-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent"
                  >
                    {abierto ? "Ocultar" : "Ver detalle"}{abierto ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
                  </button>
                </td>
              </tr>
              {abierto && (
                <tr id={`detalle-${fila.id}`} className="max-md:block">
                  <td colSpan={7} className="border-t border-brand-line bg-brand-cream p-4 max-md:block">
                    <DetalleAuditoria fila={fila} sedes={sedes} />
                  </td>
                </tr>
              )}
            </Fragment>
          );
        })}
        {!items.length && <tr className="max-md:block"><td colSpan={7} className="py-12 text-center text-brand-muted max-md:block">{mensajeVacio}</td></tr>}
      </tbody>
    </table>
  );
}
