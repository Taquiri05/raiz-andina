import { useRef } from "react";
import { Ban, Check, Layers, MapPin, Search, Users, X } from "lucide-react";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Button } from "@/components/ui/Button";
import { Label } from "@/components/ui/Label";
import { ETIQUETAS_ROL, ETIQUETAS_ROL_PLURAL, PESTANAS_ESTADO, ROLES_PERSONAL, hayFiltrosDeCuentas } from "@/utils/cuentas";
import { ASPECTO_ROL } from "./aspectoCuentas";

const IDS = { pestanas: "cuentas-pestanas", panel: "cuentas-panel" };
export const idPestana = (id) => `${IDS.pestanas}-${id}`;
export const ID_PANEL_CUENTAS = IDS.panel;
const ICONOS_ESTADO = { activas: Check, inactivas: Ban, todas: Layers };

/** Tarjetas de arriba: cuentas activas en total y por rol. */
export function ResumenCuentas({ resumen }) {
  const tarjetas = [
    { clave: "total", titulo: "Cuentas activas", valor: resumen.total, tono: "oliva", icono: Users },
    ...ROLES_PERSONAL.map((rol) => ({ clave: rol, titulo: ETIQUETAS_ROL_PLURAL[rol], valor: resumen[rol], ...ASPECTO_ROL[rol] })),
  ];
  return (
    <section aria-label="Resumen de cuentas activas" data-resumen-cuentas className="cuentas-resumen">
      {tarjetas.map(({ clave, titulo, valor, tono, icono: Icono }) => (
        <div key={clave} data-resumen={clave} data-tono={tono} className="cuentas-metrica">
          <span className="cuentas-metrica-emblema" aria-hidden="true"><Icono /></span>
          <p>{titulo}<strong>{valor}</strong></p>
        </div>
      ))}
    </section>
  );
}

/** Buscador, filtros por rol y sede (solo sedes activas) y pestañas Activas / Inactivas / Todas con teclado (flechas). */
export function FiltrosCuentas({ filtros, onCambiar, sedesActivas, conteo, accion }) {
  const refs = useRef({});
  const buscador = useRef(null);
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
    <div className="cuentas-filtros" data-filtros-cuentas>
      <div className="cuentas-controles">
        <div className="cuentas-busqueda">
          <Label htmlFor="cuentas-buscar"><Search aria-hidden="true" /> Buscar por nombre o correo</Label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-muted" aria-hidden="true" />
            <Input
              id="cuentas-buscar"
              ref={buscador}
              type="search"
              className="pl-10 text-base"
              placeholder="Ej. Ana o ana@raizandina.pe"
              value={filtros.busqueda}
              onChange={(e) => cambiar({ busqueda: e.target.value })}
            />
          </div>
        </div>
        <div>
          <Label htmlFor="cuentas-rol"><Users aria-hidden="true" /> Rol</Label>
          <Select id="cuentas-rol" className="text-base" value={filtros.rol} onChange={(e) => cambiar({ rol: e.target.value })}>
            <option value="">Todos los roles</option>
            {ROLES_PERSONAL.map((rol) => <option key={rol} value={rol}>{ETIQUETAS_ROL[rol]}</option>)}
          </Select>
        </div>
        <div>
          <Label htmlFor="cuentas-sede"><MapPin aria-hidden="true" /> Sede</Label>
          <Select id="cuentas-sede" className="text-base" value={filtros.sedeId} onChange={(e) => cambiar({ sedeId: e.target.value })}>
            <option value="">Todas las sedes</option>
            {sedesActivas.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
          </Select>
        </div>
        {accion && <div className="cuentas-crear">{accion}</div>}
      </div>

      <div className="cuentas-filtros-estado">
        <div role="tablist" aria-label="Estado de las cuentas" className="cuentas-pestanas">
          {PESTANAS_ESTADO.map((pestana, indice) => {
            const activa = filtros.estado === pestana.id;
            const Icono = ICONOS_ESTADO[pestana.id];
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
                className="cuentas-pestana"
              >
                {pestana.etiqueta} <span className="cuentas-pestana-conteo">({conteo[pestana.id]})</span><Icono aria-hidden="true" />
              </button>
            );
          })}
        </div>
        {hayFiltrosDeCuentas(filtros) && (
          <Button type="button" variant="ghost" size="sm" onClick={() => {
            cambiar({ busqueda: "", rol: "", sedeId: "" });
            buscador.current?.focus();
          }}>
            <X className="h-4 w-4" aria-hidden="true" /> Limpiar filtros
          </Button>
        )}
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
      <div className="cuentas-resumen">
        {Array.from({ length: 4 }, (_, i) => <Bloque key={i} className="h-24" />)}
      </div>
      <Bloque className="h-14" />
      {Array.from({ length: 5 }, (_, i) => <Bloque key={i} className="h-16" />)}
    </div>
  );
}
