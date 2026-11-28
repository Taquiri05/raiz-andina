import { useEffect, useId, useRef, useState } from "react";
import { Activity, Ban, CalendarDays, Check, ChevronDown, Ellipsis, KeyRound, Layers, Mail, MapPin, Pencil, Power, PowerOff, Settings, Shield, UserRound } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { formatearTelefono } from "@/utils/peru";
import { etiquetaRol, nombreDeSede, ultimoAcceso } from "@/utils/cuentas";
import { ASPECTO_ROL } from "./aspectoCuentas";

const COLUMNAS = [
  { titulo: "Nombre", icono: UserRound }, { titulo: "Correo", icono: Mail },
  { titulo: "Rol", icono: Layers }, { titulo: "Sede", icono: MapPin },
  { titulo: "Estado", icono: Activity }, { titulo: "Último acceso", icono: CalendarDays },
  { titulo: "Acciones", icono: Settings },
];

/** Acciones de cada cuenta. Restablecer contraseña solo existe para cuentas activas (el servidor lo exige). */
export function accionesDeCuenta(cuenta) {
  return [
    { id: "editar", etiqueta: "Editar", Icono: Pencil },
    { id: "sede", etiqueta: "Cambiar de sede", Icono: MapPin },
    ...(cuenta.activo ? [{ id: "restablecer", etiqueta: "Restablecer contraseña", Icono: KeyRound }] : []),
    cuenta.activo
      ? { id: "desactivar", etiqueta: "Desactivar", Icono: PowerOff }
      : { id: "activar", etiqueta: "Activar", Icono: Power },
  ];
}

/**
 * Menú «⋯» accesible: el botón abre un menú (`role="menu"`); con flechas se recorre, Escape cierra y devuelve el foco,
 * Tab o un clic fuera lo cierran. `abiertoInicial` solo sirve para dibujarlo abierto en pruebas.
 */
export function MenuAcciones({ cuenta, onAccion, ocupada = false, abiertoInicial = false }) {
  const [abierto, setAbierto] = useState(abiertoInicial);
  const raiz = useRef(null);
  const boton = useRef(null);
  const menuId = useId();
  const acciones = accionesDeCuenta(cuenta);

  const items = () => [...(raiz.current?.querySelectorAll('[role="menuitem"]') || [])];

  useEffect(() => {
    if (!abierto) return undefined;
    const cerrarAfuera = (evento) => {
      if (raiz.current && !raiz.current.contains(evento.target)) setAbierto(false);
    };
    document.addEventListener("mousedown", cerrarAfuera);
    if (!abiertoInicial) items()[0]?.focus();
    return () => document.removeEventListener("mousedown", cerrarAfuera);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto]);

  const alTeclear = (evento) => {
    if (!abierto) return;
    const lista = items();
    const actual = lista.indexOf(document.activeElement);
    const mover = (indice) => { evento.preventDefault(); lista[(indice + lista.length) % lista.length]?.focus(); };
    if (evento.key === "ArrowDown") mover(actual + 1);
    else if (evento.key === "ArrowUp") mover(actual < 0 ? -1 : actual - 1);
    else if (evento.key === "Home") mover(0);
    else if (evento.key === "End") mover(-1);
    else if (evento.key === "Escape") { evento.preventDefault(); setAbierto(false); boton.current?.focus(); }
    else if (evento.key === "Tab") setAbierto(false);
  };

  return (
    <div ref={raiz} className="relative inline-block text-left" onKeyDown={alTeclear} data-menu-cuenta>
      <Button
        ref={boton}
        type="button"
        variant="outline"
        size="sm"
        className="cuentas-accion"
        aria-haspopup="menu"
        aria-expanded={abierto}
        aria-controls={abierto ? menuId : undefined}
        aria-label={`Acciones de ${cuenta.nombre}`}
        title="Acciones"
        disabled={ocupada}
        onClick={() => setAbierto((v) => !v)}
      >
        {ocupada ? <Spinner size="sm" /> : <Ellipsis aria-hidden="true" />}
        Acciones <ChevronDown aria-hidden="true" />
      </Button>
      {abierto && (
        <ul
          id={menuId}
          role="menu"
          aria-label={`Acciones de ${cuenta.nombre}`}
          className="cuentas-menu"
        >
          {acciones.map(({ id, etiqueta, Icono }) => (
            <li key={id} role="none">
              <button
                type="button"
                role="menuitem"
                tabIndex={-1}
                data-accion={id}
                className="flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-left text-base font-semibold text-brand-ink hover:bg-brand-orange-light focus:bg-brand-orange-light focus:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent"
                onClick={() => { setAbierto(false); boton.current?.focus(); onAccion(id, cuenta); }}
              >
                <Icono className="h-5 w-5 shrink-0 text-brand-accent" aria-hidden="true" /> {etiqueta}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function InsigniaEstado({ activo }) {
  const Icono = activo ? Check : Ban;
  return <span className="cuentas-insignia cuentas-estado" data-activa={activo}><Icono aria-hidden="true" /><span>{activo ? "Activa" : "Inactiva"}</span></span>;
}

function InsigniaRol({ rol }) {
  const { tono, icono: Icono } = ASPECTO_ROL[rol] || { icono: Shield };
  return <span className="cuentas-insignia cuentas-rol" data-tono={tono}><Icono aria-hidden="true" /><span>{etiquetaRol(rol)}</span></span>;
}

function AvatarCuenta() {
  return <span className="cuentas-avatar" aria-hidden="true"><UserRound /></span>;
}

/** Tabla de escritorio. Sin contenedor con desplazamiento para que el menú «⋯» no quede recortado. */
export function TablaCuentas({ cuentas, sedes, onAccion, idsEnVuelo = new Set(), menuAbiertoId = null }) {
  return (
    <table className="cuentas-tabla" data-tabla-cuentas>
      <caption className="sr-only">Cuentas de personal</caption>
      <thead>
        <tr>
          {COLUMNAS.map(({ titulo, icono: Icono }) => (
            <th key={titulo} scope="col">{titulo}<Icono aria-hidden="true" /></th>
          ))}
        </tr>
      </thead>
      <tbody>
        {cuentas.map((c) => (
          <tr key={c.id} data-cuenta={c.email}>
            <th scope="row"><span className="cuentas-nombre"><AvatarCuenta /><span>{c.nombre}</span></span></th>
            <td>
              {c.email}
              {c.telefono && <span className="block text-brand-muted">{formatearTelefono(c.telefono)}</span>}
            </td>
            <td><InsigniaRol rol={c.rol} /></td>
            <td>{nombreDeSede(sedes, c.sede_id)}</td>
            <td><InsigniaEstado activo={c.activo} /></td>
            <td>{ultimoAcceso(c.ultimo_acceso)}</td>
            <td>
              <MenuAcciones cuenta={c} onAccion={onAccion} ocupada={idsEnVuelo.has(c.id)} abiertoInicial={menuAbiertoId === c.id} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Tarjetas para móvil y tablet: cada dato con su etiqueta, sin tabla ni desplazamiento horizontal. */
export function TarjetasCuentas({ cuentas, sedes, onAccion, idsEnVuelo = new Set(), menuAbiertoId = null }) {
  return (
    <ul className="cuentas-tarjetas" data-tarjetas-cuentas>
      {cuentas.map((c) => (
        <li key={c.id}>
          <Card data-cuenta={c.email} className="cuentas-tarjeta">
            <CardContent className="space-y-3 p-4">
              <div className="cuentas-nombre">
                <AvatarCuenta />
                <div className="min-w-0">
                  <h3 className="text-lg font-bold text-brand-ink">{c.nombre}</h3>
                  <p className="text-base text-brand-muted">{c.email}</p>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <InsigniaRol rol={c.rol} />
                <InsigniaEstado activo={c.activo} />
              </div>
              <dl className="cuentas-tarjeta-datos">
                <dt className="font-semibold text-brand-muted">Sede</dt>
                <dd className="text-brand-ink">{nombreDeSede(sedes, c.sede_id)}</dd>
                <dt className="font-semibold text-brand-muted">Último acceso</dt>
                <dd className="text-brand-ink">{ultimoAcceso(c.ultimo_acceso)}</dd>
                {c.telefono && (
                  <>
                    <dt className="font-semibold text-brand-muted">Teléfono</dt>
                    <dd className="text-brand-ink">{formatearTelefono(c.telefono)}</dd>
                  </>
                )}
              </dl>
              <div className="cuentas-tarjeta-pie">
                <MenuAcciones cuenta={c} onAccion={onAccion} ocupada={idsEnVuelo.has(c.id)} abiertoInicial={menuAbiertoId === c.id} />
              </div>
            </CardContent>
          </Card>
        </li>
      ))}
    </ul>
  );
}
