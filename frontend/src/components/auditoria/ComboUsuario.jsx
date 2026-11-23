import { useEffect, useId, useMemo, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";
import { agruparUsuarios, etiquetaUsuario, rolDeUsuario, truncar } from "@/utils/auditoria";

const CONTROL =
  "min-h-12 w-full rounded-[10px] border border-brand-field bg-brand-surface py-2 pl-3 pr-10 text-base text-brand-ink placeholder:text-brand-muted focus:border-brand-accent focus:outline-none focus:ring-[3px] focus:ring-brand-accent";

/**
 * Combobox accesible de usuario (patrón ARIA 1.2 de lista con autocompletado): se escribe para filtrar y la lista muestra
 * «Personal» primero y «Clientes» después. Flechas recorren, Enter elige, Escape cierra y Tab sale sin cambiar la elección.
 * `abiertoInicial` solo sirve para dibujarlo abierto en pruebas.
 */
export function ComboUsuario({ usuarios, valor, onElegir, abiertoInicial = false, textoInicial = null }) {
  const id = useId().replaceAll(":", "");
  const seleccionado = usuarios.find((u) => String(u.id) === String(valor));
  const etiquetaActual = seleccionado ? etiquetaUsuario(seleccionado) : "";
  const [abierto, setAbierto] = useState(abiertoInicial);
  const [texto, setTexto] = useState(textoInicial ?? etiquetaActual);
  const [escribiendo, setEscribiendo] = useState(textoInicial !== null);
  const [activo, setActivo] = useState(0);
  const raiz = useRef(null);
  const entrada = useRef(null);

  const grupos = useMemo(() => agruparUsuarios(usuarios, escribiendo ? texto : ""), [usuarios, texto, escribiendo]);
  const opciones = useMemo(() => [
    { clave: "todos", valor: "", etiqueta: "Todos los usuarios", completa: "Todos los usuarios" },
    ...grupos.flatMap((g) => g.usuarios.map((u) => ({
      clave: `u${u.id}`, valor: String(u.id), etiqueta: truncar(etiquetaUsuario(u)), completa: `${etiquetaUsuario(u)} (${rolDeUsuario(u.rol)})`, grupo: g.id,
    }))),
  ], [grupos]);

  // Si cambia la elección desde fuera (Limpiar filtros, chip quitado), el campo la sigue.
  useEffect(() => {
    if (!escribiendo) setTexto(etiquetaActual);
  }, [etiquetaActual, escribiendo]);

  useEffect(() => {
    if (!abierto) return undefined;
    const fuera = (e) => { if (raiz.current && !raiz.current.contains(e.target)) cerrar(); };
    document.addEventListener("mousedown", fuera);
    return () => document.removeEventListener("mousedown", fuera);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto]);

  function cerrar() {
    setAbierto(false);
    setEscribiendo(false);
    setTexto(etiquetaActual);
  }

  const elegir = (opcion) => {
    onElegir(opcion.valor);
    setAbierto(false);
    setEscribiendo(false);
    setTexto(opcion.valor === "" ? "" : opcion.completa.replace(/ \([^)]*\)$/, ""));
    entrada.current?.focus();
  };

  const alTeclear = (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setAbierto(true); setActivo((a) => Math.min(a + 1, opciones.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setAbierto(true); setActivo((a) => Math.max(a - 1, 0)); }
    else if (e.key === "Home" && abierto) { e.preventDefault(); setActivo(0); }
    else if (e.key === "End" && abierto) { e.preventDefault(); setActivo(opciones.length - 1); }
    else if (e.key === "Enter" && abierto) { e.preventDefault(); if (opciones[activo]) elegir(opciones[activo]); }
    else if (e.key === "Escape" && abierto) { e.preventDefault(); e.stopPropagation(); cerrar(); }
    else if (e.key === "Tab") cerrar();
  };

  const listaId = `${id}-lista`;
  const sinResultados = escribiendo && texto.trim() && grupos.length === 0;
  let indice = 0;

  return (
    <div ref={raiz} className="relative" data-combo-usuario>
      <label htmlFor={`${id}-entrada`} className="block text-base font-semibold text-brand-ink">Usuario</label>
      <div className="relative mt-1">
        <input
          ref={entrada}
          id={`${id}-entrada`}
          type="text"
          role="combobox"
          aria-expanded={abierto}
          aria-controls={listaId}
          aria-autocomplete="list"
          aria-activedescendant={abierto && opciones[activo] ? `${id}-op-${opciones[activo].clave}` : undefined}
          autoComplete="off"
          className={CONTROL + " truncate"}
          placeholder="Todos los usuarios"
          title={seleccionado ? etiquetaUsuario(seleccionado) : undefined}
          value={texto}
          onChange={(e) => { setTexto(e.target.value); setEscribiendo(true); setAbierto(true); setActivo(1); }}
          onFocus={() => setAbierto(true)}
          onClick={() => setAbierto(true)}
          onKeyDown={alTeclear}
        />
        <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-muted" aria-hidden="true" />
      </div>
      {abierto && (
        <ul
          id={listaId}
          role="listbox"
          aria-label="Usuarios"
          className="absolute left-0 right-0 z-40 mt-1 max-h-72 overflow-y-auto rounded-xl border border-brand-line bg-brand-surface p-1 shadow-elevated"
        >
          {(() => {
            const todos = opciones[0];
            const filaTodos = (
              <li key={todos.clave} id={`${id}-op-${todos.clave}`} role="option" aria-selected={valor === ""} data-activa={activo === indice ? "true" : undefined}
                onMouseDown={(e) => { e.preventDefault(); elegir(todos); }} onMouseEnter={() => setActivo(0)}
                className={"flex min-h-11 cursor-pointer items-center rounded-lg px-3 text-base font-semibold text-brand-ink " + (activo === 0 ? "bg-brand-orange-light" : "hover:bg-brand-cream")}>
                {todos.etiqueta}
              </li>
            );
            indice = 1;
            return filaTodos;
          })()}
          {grupos.map((g) => (
            <li key={g.id} role="presentation">
              <ul role="group" aria-labelledby={`${id}-g-${g.id}`}>
                <li id={`${id}-g-${g.id}`} role="presentation" className="px-3 pb-1 pt-2 text-sm font-bold uppercase tracking-wide text-brand-muted">{g.titulo}</li>
                {g.usuarios.map((u) => {
                  const posicion = indice++;
                  const op = opciones[posicion];
                  return (
                    <li
                      key={u.id} id={`${id}-op-${op.clave}`} role="option" aria-selected={String(u.id) === String(valor)} title={op.completa}
                      data-activa={activo === posicion ? "true" : undefined}
                      onMouseDown={(e) => { e.preventDefault(); elegir(op); }} onMouseEnter={() => setActivo(posicion)}
                      className={"flex min-h-11 cursor-pointer items-center rounded-lg px-3 text-base text-brand-ink " + (activo === posicion ? "bg-brand-orange-light" : "hover:bg-brand-cream")}
                    >
                      <span className="truncate">{op.etiqueta}</span>
                    </li>
                  );
                })}
              </ul>
            </li>
          ))}
          {sinResultados && <li role="presentation" className="px-3 py-3 text-base text-brand-muted">Ningún usuario coincide con la búsqueda.</li>}
        </ul>
      )}
    </div>
  );
}
