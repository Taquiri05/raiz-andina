import { Eraser, Filter, Search, X } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { ComboUsuario } from "@/components/auditoria/ComboUsuario";
import { chipsDeFiltros, opcionesAcciones, opcionesEntidades, validarRangoFechas } from "@/utils/auditoria";

const ETIQUETA = "block text-base font-semibold text-brand-ink";
const CONTROL =
  "mt-1 min-h-12 w-full rounded-[10px] border border-brand-field bg-brand-surface px-3 py-2 text-base text-brand-ink focus:border-brand-accent focus:outline-none focus:ring-[3px] focus:ring-brand-accent";

/**
 * Filtros en cuadrícula: fila 1 Usuario (combobox), Sede, Entidad y Acción; fila 2 Desde, Hasta y los botones.
 * 4 columnas en pantallas anchas, 2 en medianas y 1 en angostas. Debajo, los chips de filtros aplicados.
 */
export function FiltrosAuditoria({ borrador, onCambiar, onAplicar, onLimpiar, onQuitar, consulta, usuarios, sedes, cargando, comboAbierto = false }) {
  const errorFechas = validarRangoFechas(borrador.fecha_desde, borrador.fecha_hasta);
  const chips = chipsDeFiltros(consulta, { usuarios, sedes });
  const cambiar = (e) => onCambiar(e.target.name, e.target.value);

  return (
    <div className="mb-3" data-filtros-auditoria>
      <form onSubmit={onAplicar} className="auditoria-formulario grid gap-x-4 gap-y-3 sm:grid-cols-2 xl:grid-cols-4" aria-labelledby="auditoria-filtros-titulo" noValidate>
        <h3 id="auditoria-filtros-titulo"><Filter aria-hidden="true" /> Filtros de consulta</h3>
        <ComboUsuario usuarios={usuarios} valor={borrador.usuario_id} onElegir={(id) => onCambiar("usuario_id", id)} abiertoInicial={comboAbierto} />
        <div>
          <label htmlFor="auditoria-sede" className={ETIQUETA}>Sede</label>
          <select id="auditoria-sede" name="sede_id" value={borrador.sede_id} onChange={cambiar} className={CONTROL}>
            <option value="">Todas las sedes</option>
            {sedes.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="auditoria-entidad" className={ETIQUETA}>Entidad</label>
          <select id="auditoria-entidad" name="entidad" value={borrador.entidad} onChange={cambiar} className={CONTROL}>
            <option value="">Todas las entidades</option>
            {opcionesEntidades().map((o) => <option key={o.valor} value={o.valor}>{o.texto}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="auditoria-accion" className={ETIQUETA}>Acción</label>
          <select id="auditoria-accion" name="accion" value={borrador.accion} onChange={cambiar} className={CONTROL}>
            <option value="">Todas las acciones</option>
            {opcionesAcciones().map((o) => <option key={o.valor} value={o.valor}>{o.texto}</option>)}
          </select>
        </div>

        <div>
          <label htmlFor="auditoria-desde" className={ETIQUETA}>Desde</label>
          <input id="auditoria-desde" name="fecha_desde" type="date" value={borrador.fecha_desde} onChange={cambiar} className={CONTROL} aria-invalid={errorFechas ? true : undefined} aria-describedby={errorFechas ? "auditoria-error-fechas" : undefined} />
        </div>
        <div>
          <label htmlFor="auditoria-hasta" className={ETIQUETA}>Hasta</label>
          <input id="auditoria-hasta" name="fecha_hasta" type="date" value={borrador.fecha_hasta} onChange={cambiar} className={CONTROL} aria-invalid={errorFechas ? true : undefined} aria-describedby={errorFechas ? "auditoria-error-fechas" : undefined} />
        </div>
        <div className="flex flex-wrap items-end gap-3 sm:col-span-2" data-botones-filtros>
          <Button type="submit" className="text-base" disabled={cargando || Boolean(errorFechas)}><Search aria-hidden="true" /> Filtrar</Button>
          <Button type="button" variant="outline" className="auditoria-secundario text-base" disabled={cargando} onClick={onLimpiar}><Eraser aria-hidden="true" /> Limpiar filtros</Button>
        </div>
        {errorFechas && <p id="auditoria-error-fechas" role="alert" className="text-base font-semibold text-brand-error sm:col-span-2 xl:col-span-4">{errorFechas}</p>}
      </form>
      {chips.length > 0 && (
        <ul className="mt-3 flex flex-wrap gap-2" aria-label="Filtros aplicados" data-chips-auditoria>
          {chips.map((chip) => (
            <li key={chip.clave} className="inline-flex items-center gap-1 rounded-full border border-brand-line bg-brand-cream py-1 pl-3 pr-1 text-base text-brand-ink">
              <span className="max-w-[16rem] truncate" title={chip.texto}>{chip.texto}</span>
              <button type="button" onClick={() => onQuitar(chip.clave)} aria-label={`Quitar filtro ${chip.texto}`} className="flex h-11 w-11 items-center justify-center rounded-full hover:bg-brand-orange-light focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent">
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
