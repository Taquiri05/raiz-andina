import { ClipboardList, FileSpreadsheet } from "lucide-react";
import { PERIODOS, tarjetasResumen, validarRangoPersonalizado } from "@/utils/movimientos";
import { TIPOS_MOVIMIENTO } from "@/utils/tiposMovimiento";
import { formatearSoles } from "@/utils/costos";
import { ListaMovimientos } from "@/components/inventario/ListaMovimientos";
import { Paginador } from "@/components/admin/Paginador";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert, EmptyState, LoadingPage, Spinner } from "@/components/ui/Spinner";

/** Filtros de periodo (Hoy, 7 días, 30 días, Este mes, Personalizado dd/mm/aaaa). Compartido con el kardex del insumo. */
export function FiltroPeriodo({ filtros, onFiltros, hoyISO }) {
  const personalizado = filtros.periodo === "PERSONALIZADO";
  const errores = personalizado ? validarRangoPersonalizado({ desde: filtros.desde, hasta: filtros.hasta }, hoyISO) : {};
  return (
    <>
      <label className="block text-base font-semibold text-brand-ink">
        Periodo
        <Select className="min-h-11 text-base" value={filtros.periodo} onChange={(e) => onFiltros({ ...filtros, periodo: e.target.value })}>
          {PERIODOS.map((p) => (
            <option key={p.clave} value={p.clave}>{p.etiqueta}</option>
          ))}
        </Select>
      </label>
      {personalizado && (
        <>
          {[["desde", "Desde"], ["hasta", "Hasta"]].map(([campo, rotulo]) => (
            <label key={campo} className="block text-base font-semibold text-brand-ink">
              {rotulo} (dd/mm/aaaa)
              <Input inputMode="numeric" placeholder="dd/mm/aaaa" maxLength={10} className="min-h-11 text-base" value={filtros[campo]} onChange={(e) => onFiltros({ ...filtros, [campo]: e.target.value })} error={errores[campo]} />
              {errores[campo] && <span className="mt-1 block text-sm text-brand-error" role="alert">{errores[campo]}</span>}
            </label>
          ))}
        </>
      )}
    </>
  );
}

function Resumen({ resumen }) {
  const tarjetas = tarjetasResumen(resumen);
  if (tarjetas.length === 0) return null;
  return (
    <ul className="grid grid-cols-2 gap-3 lg:grid-cols-5" aria-label="Resumen del periodo" data-resumen-movimientos>
      {tarjetas.map((t) => (
        <li key={t.clave} className="rounded-xl border border-brand-line bg-brand-surface p-4 shadow-card" data-resumen={t.clave}>
          <p className="font-display text-3xl font-extrabold tabular-nums text-brand-ink">{t.soles ? formatearSoles(t.valor) : t.valor}</p>
          <p className="text-base font-semibold text-brand-muted">{t.etiqueta}</p>
        </li>
      ))}
    </ul>
  );
}

/**
 * Movimientos del inventario con filtros (periodo, tipo, insumo, código de pedido), resumen del periodo, agrupación por día
 * y exportación del kardex a Excel con los mismos filtros. Un movimiento nunca se edita ni se borra.
 */
export function MovimientosInventario({ datos, cargando, resumen, insumos, filtros, onFiltros, onPagina, hoyISO, onExportar, exportando, errorExportar, incluirDesactivados = false, onIncluirDesactivados = () => {} }) {
  const hayFiltros = Boolean(filtros.tipo || filtros.insumo_id || String(filtros.codigo || "").trim());
  const erroresRango = filtros.periodo === "PERSONALIZADO" ? validarRangoPersonalizado({ desde: filtros.desde, hasta: filtros.hasta }, hoyISO) : {};
  const rangoInvalido = Object.keys(erroresRango).length > 0;
  const hayCostos = (datos?.items || []).some((m) => m.saldo_valorizado !== null && m.saldo_valorizado !== undefined);
  const unidades = new Map(insumos.map((i) => [i.id, i.unidad]));
  const items = (datos?.items || []).map((m) => ({ ...m, unidad: m.unidad || unidades.get(m.insumo_id) }));

  return (
    <section id="inventario-movimientos" aria-labelledby="movimientos-heading" className="inventario-seccion inventario-movimientos" tabIndex={-1}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 id="movimientos-heading" className="flex items-center gap-2 font-display text-2xl font-extrabold text-brand-ink">
          <ClipboardList className="h-6 w-6 text-brand-orange" aria-hidden="true" /> Movimientos recientes
        </h3>
        <div className="inventario-movimientos-acciones flex flex-wrap items-center gap-3">
          <label className="flex min-h-11 cursor-pointer items-center gap-2 text-base font-semibold text-brand-ink">
            <input type="checkbox" role="switch" className="h-5 w-5" checked={incluirDesactivados} onChange={(e) => onIncluirDesactivados(e.target.checked)} data-incluir-desactivados />
            Incluir desactivados
          </label>
          <Button variant="outline" className="min-h-11 border-2 text-base font-bold" onClick={onExportar} disabled={exportando || rangoInvalido} data-exportar-excel>
            {exportando ? <Spinner size="sm" /> : <FileSpreadsheet className="h-5 w-5" aria-hidden="true" />} Exportar a Excel
          </Button>
        </div>
      </div>
      {errorExportar && <Alert variant="error">{errorExportar}</Alert>}

      <div className="inventario-filtros inventario-filtros-movimientos" data-filtros-movimientos>
        <FiltroPeriodo filtros={filtros} onFiltros={onFiltros} hoyISO={hoyISO} />
        <label className="block text-base font-semibold text-brand-ink">
          Tipo
          <Select className="min-h-11 text-base" value={filtros.tipo} onChange={(e) => onFiltros({ ...filtros, tipo: e.target.value })}>
            <option value="">Todos los tipos</option>
            {Object.entries(TIPOS_MOVIMIENTO).map(([valor, { etiqueta }]) => (
              <option key={valor} value={valor}>{etiqueta}</option>
            ))}
          </Select>
        </label>
        <label className="block text-base font-semibold text-brand-ink">
          Insumo
          <Select className="min-h-11 text-base" value={filtros.insumo_id} onChange={(e) => onFiltros({ ...filtros, insumo_id: e.target.value })}>
            <option value="">Todos los insumos</option>
            {insumos.map((i) => (
              <option key={i.id} value={i.id}>{i.nombre}</option>
            ))}
          </Select>
        </label>
        <label className="block text-base font-semibold text-brand-ink">
          Código de pedido
          <Input type="search" className="min-h-11 text-base" placeholder="RAIZ-" value={filtros.codigo} onChange={(e) => onFiltros({ ...filtros, codigo: e.target.value })} />
        </label>
      </div>

      <Resumen resumen={resumen} />

      {cargando && !datos ? (
        <LoadingPage message="Cargando movimientos…" />
      ) : !datos || datos.items.length === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title={hayFiltros ? "No hay movimientos con estos filtros" : "No hay movimientos en este periodo"}
          description={hayFiltros ? "Prueba con otro periodo, tipo, insumo o código." : "Las reposiciones, ajustes y ventas aparecerán aquí."}
        />
      ) : (
        <div aria-busy={cargando}>
          <ListaMovimientos items={items} hoyISO={hoyISO} mostrarCosto={hayCostos} etiqueta="Movimientos recientes" />
          <Paginador total={datos.total} page={datos.pagina} pages={datos.paginas} onChange={onPagina} cargando={cargando} etiqueta="movimientos" />
        </div>
      )}
    </section>
  );
}
