import { useRef } from "react";
import { Search, X } from "lucide-react";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Button } from "@/components/ui/Button";
import { Label } from "@/components/ui/Label";
import { Card, CardContent } from "@/components/ui/Card";
import { ETIQUETAS_ROL, ETIQUETAS_ROL_PLURAL, PESTANAS_ESTADO, ROLES_PERSONAL, hayFiltrosDeCuentas } from "@/utils/cuentas";

const IDS = { pestanas: "cuentas-pestanas", panel: "cuentas-panel" };
export const idPestana = (id) => `${IDS.pestanas}-${id}`;
export const ID_PANEL_CUENTAS = IDS.panel;

/** Tarjetas de arriba: cuentas activas en total y por rol. */
export function ResumenCuentas({ resumen }) {
  const tarjetas = [
    { clave: "total", titulo: "Cuentas activas", valor: resumen.total },
    ...ROLES_PERSONAL.map((rol) => ({ clave: rol, titulo: ETIQUETAS_ROL_PLURAL[rol], valor: resumen[rol] })),
  ];
  return (
    <section aria-label="Resumen de cuentas activas" data-resumen-cuentas className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
      {tarjetas.map((t) => (
        <Card key={t.clave} data-resumen={t.clave}>
          <CardContent className="p-4">
            <p className="text-base font-semibold text-brand-muted">{t.titulo}</p>
            <p className="mt-1 font-display text-3xl font-extrabold text-brand-ink">{t.valor}</p>
          </CardContent>
        </Card>
      ))}
    </section>
  );
}

/** Buscador, filtros por rol y sede (solo sedes activas) y pestañas Activas / Inactivas / Todas con teclado (flechas). */
export function FiltrosCuentas({ filtros, onCambiar, sedesActivas, conteo }) {
  const refs = useRef({});
  const cambiar = (parche) => onCambiar({ ...filtros, ...parche });

  const alTeclear = (evento, indice) => {
    const paso = { ArrowRight: 1, ArrowLeft: -1 }[evento.key];
    const destino = evento.key === "Home" ? 0 : evento.key === "End" ? PESTANAS_ESTADO.length - 1
      : paso ? (indice + paso + PESTANAS_ESTADO.length) % PESTANAS_ESTADO.length : null;
    if (destino === null) return;
    evento.preventDefault();
    const pestana = PESTANAS_ESTADO[destino];
    cambiar({ estado: pestana.id });
    refs.current[pestana.id]?.focus();
  };

  return (
    <div className="mb-4 space-y-4" data-filtros-cuentas>
      <div className="grid gap-3 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)_auto] md:items-end">
        <div>
          <Label htmlFor="cuentas-buscar">Buscar por nombre o correo</Label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-muted" aria-hidden="true" />
            <Input
              id="cuentas-buscar"
              type="search"
              className="pl-10 text-base"
              placeholder="Ej. Ana o ana@raizandina.pe"
              value={filtros.busqueda}
              onChange={(e) => cambiar({ busqueda: e.target.value })}
            />
          </div>
        </div>
        <div>
          <Label htmlFor="cuentas-rol">Rol</Label>
          <Select id="cuentas-rol" className="text-base" value={filtros.rol} onChange={(e) => cambiar({ rol: e.target.value })}>
            <option value="">Todos los roles</option>
            {ROLES_PERSONAL.map((rol) => <option key={rol} value={rol}>{ETIQUETAS_ROL[rol]}</option>)}
          </Select>
        </div>
        <div>
          <Label htmlFor="cuentas-sede">Sede</Label>
          <Select id="cuentas-sede" className="text-base" value={filtros.sedeId} onChange={(e) => cambiar({ sedeId: e.target.value })}>
            <option value="">Todas las sedes</option>
            {sedesActivas.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
          </Select>
        </div>
        {hayFiltrosDeCuentas(filtros) && (
          <Button type="button" variant="outline" className="text-base" onClick={() => cambiar({ busqueda: "", rol: "", sedeId: "" })}>
            <X className="h-4 w-4" aria-hidden="true" /> Limpiar filtros
          </Button>
        )}
      </div>

      <div role="tablist" aria-label="Estado de las cuentas" className="flex flex-wrap gap-2 border-b border-brand-line">
        {PESTANAS_ESTADO.map((pestana, indice) => {
          const activa = filtros.estado === pestana.id;
          return (
            <button
              key={pestana.id}
              ref={(el) => { refs.current[pestana.id] = el; }}
              id={idPestana(pestana.id)}
              role="tab"
              type="button"
              aria-selected={activa}
              aria-controls={IDS.panel}
              tabIndex={activa ? 0 : -1}
              onClick={() => cambiar({ estado: pestana.id })}
              onKeyDown={(e) => alTeclear(e, indice)}
              className={
                "min-h-11 rounded-t-lg border-b-4 px-4 text-base font-bold focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent " +
                (activa ? "border-brand-accent text-brand-ink" : "border-transparent text-brand-muted hover:text-brand-ink")
              }
            >
              {pestana.etiqueta} <span className="font-semibold">({conteo[pestana.id]})</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

function Bloque({ className = "" }) {
  return <div className={`animate-pulse rounded-xl bg-brand-line/60 ${className}`} aria-hidden="true" />;
}

/** Esqueleto de carga con la forma final: tarjetas, filtros y filas, para que no salte el diseño. */
export function EsqueletoCuentas() {
  return (
    <div className="space-y-4" role="status" aria-live="polite" aria-busy="true" data-esqueleto-cuentas>
      <span className="sr-only">Cargando cuentas...</span>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {Array.from({ length: 4 }, (_, i) => <Bloque key={i} className="h-24" />)}
      </div>
      <Bloque className="h-14" />
      {Array.from({ length: 5 }, (_, i) => <Bloque key={i} className="h-16" />)}
    </div>
  );
}
