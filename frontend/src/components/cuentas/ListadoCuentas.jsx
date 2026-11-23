import { useEffect, useId, useRef, useState } from "react";
import { KeyRound, MapPin, Pencil, Power, PowerOff } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { formatearTelefono } from "@/utils/peru";
import { etiquetaRol, nombreDeSede, ultimoAcceso } from "@/utils/cuentas";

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
        size="icon"
        aria-haspopup="menu"
        aria-expanded={abierto}
        aria-controls={abierto ? menuId : undefined}
        aria-label={`Acciones de ${cuenta.nombre}`}
        title="Acciones"
        disabled={ocupada}
        onClick={() => setAbierto((v) => !v)}
      >
        {ocupada ? <Spinner size="sm" /> : <span aria-hidden="true" className="text-xl font-extrabold leading-none">⋯</span>}
      </Button>
      {abierto && (
        <ul
          id={menuId}
          role="menu"
          aria-label={`Acciones de ${cuenta.nombre}`}
          className="absolute right-0 top-full z-30 mt-1 w-64 rounded-xl border border-brand-line bg-brand-surface p-1 shadow-elevated"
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

const InsigniaEstado = ({ activo }) => (
  <Badge variant={activo ? "success" : "danger"} className="text-base">{activo ? "Activa" : "Inactiva"}</Badge>
);

/** Tabla de escritorio. Sin contenedor con desplazamiento para que el menú «⋯» no quede recortado. */
export function TablaCuentas({ cuentas, sedes, onAccion, idsEnVuelo = new Set(), menuAbiertoId = null }) {
  return (
    <table className="w-full border-separate border-spacing-0 overflow-visible rounded-xl border border-brand-line bg-brand-surface text-base" data-tabla-cuentas>
      <caption className="sr-only">Cuentas de personal</caption>
      <thead>
        <tr className="bg-brand-cream text-left text-brand-ink">
          {["Nombre", "Correo", "Rol", "Sede", "Estado", "Último acceso"].map((titulo) => (
            <th key={titulo} scope="col" className="border-b border-brand-line px-4 py-3 font-bold">{titulo}</th>
          ))}
          <th scope="col" className="border-b border-brand-line px-4 py-3 text-right font-bold"><span className="sr-only">Acciones</span></th>
        </tr>
      </thead>
      <tbody>
        {cuentas.map((c) => (
          <tr key={c.id} data-cuenta={c.email} className="align-middle">
            <th scope="row" className="border-b border-brand-line px-4 py-3 text-left font-semibold text-brand-ink">{c.nombre}</th>
            <td className="break-all border-b border-brand-line px-4 py-3 text-brand-ink">
              {c.email}
              {c.telefono && <span className="block text-brand-muted">{formatearTelefono(c.telefono)}</span>}
            </td>
            <td className="border-b border-brand-line px-4 py-3"><Badge variant="info" className="text-base">{etiquetaRol(c.rol)}</Badge></td>
            <td className="border-b border-brand-line px-4 py-3 text-brand-ink">{nombreDeSede(sedes, c.sede_id)}</td>
            <td className="border-b border-brand-line px-4 py-3"><InsigniaEstado activo={c.activo} /></td>
            <td className="border-b border-brand-line px-4 py-3 text-brand-ink">{ultimoAcceso(c.ultimo_acceso)}</td>
            <td className="border-b border-brand-line px-4 py-3 text-right">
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
    <ul className="grid gap-3" data-tarjetas-cuentas>
      {cuentas.map((c) => (
        <li key={c.id}>
          <Card data-cuenta={c.email}>
            <CardContent className="space-y-3 p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="break-words text-lg font-bold text-brand-ink">{c.nombre}</h3>
                  <p className="break-all text-base text-brand-muted">{c.email}</p>
                </div>
                <MenuAcciones cuenta={c} onAccion={onAccion} ocupada={idsEnVuelo.has(c.id)} abiertoInicial={menuAbiertoId === c.id} />
              </div>
              <div className="flex flex-wrap gap-2">
                <Badge variant="info" className="text-base">{etiquetaRol(c.rol)}</Badge>
                <InsigniaEstado activo={c.activo} />
              </div>
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-base">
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
            </CardContent>
          </Card>
        </li>
      ))}
    </ul>
  );
}
