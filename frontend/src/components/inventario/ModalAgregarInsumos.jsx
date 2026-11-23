import { useEffect, useMemo, useState } from "react";
import { Plus, Search, Trash2 } from "lucide-react";
import { inventarioService } from "@/services/inventarioService";
import { getErrorMessage } from "@/services/api";
import { UNIDADES_INSUMO } from "@/utils/inventario";
import {
  aplicarATodosCategoria,
  armarCuerpoLote,
  claveItem,
  filtrarCatalogo,
  mensajeResultadoLote,
  nombresRegistrados,
  normalizarNombre,
  validarLote,
} from "@/utils/catalogoInsumos";
import { Modal } from "@/components/admin/AdminCards";
import { CampoCosto } from "@/components/inventario/CampoCosto";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert, Spinner } from "@/components/ui/Spinner";
import { cn } from "@/lib/utils";

const OTRO = "__OTRO__";
const CAMPO = "mt-1 min-h-11 text-base";
const FILA = "grid gap-3 p-3 sm:grid-cols-[minmax(0,1fr)_9rem_7rem_7rem_9rem] sm:items-start";

function CampoNumero({ etiqueta, valor, onCambio, error, deshabilitado, nombre }) {
  return (
    <label className="block text-sm font-semibold text-brand-ink">
      {etiqueta}
      <Input type="number" inputMode="decimal" min="0" step="0.001" className={CAMPO} value={valor ?? ""} onChange={(e) => onCambio(e.target.value)} error={error} disabled={deshabilitado} aria-label={`${etiqueta} de ${nombre}`} />
      {error && <span className="mt-1 block text-sm text-brand-error" role="alert">{error}</span>}
    </label>
  );
}

function CampoUnidad({ valor, onCambio, deshabilitado, nombre }) {
  return (
    <label className="block text-sm font-semibold text-brand-ink">
      Unidad
      <Select className={CAMPO} value={valor} onChange={(e) => onCambio(e.target.value)} disabled={deshabilitado} aria-label={`Unidad de ${nombre}`}>
        {UNIDADES_INSUMO.map((u) => (
          <option key={u.valor} value={u.valor}>{u.etiqueta}</option>
        ))}
      </Select>
    </label>
  );
}

/**
 * «Agregar insumos»: elige insumos de un catálogo por categorías (unidad ya cargada) y completa solo las cantidades.
 * Los ya registrados quedan deshabilitados; «Otro insumo» permite uno personalizado sin duplicar por nombre normalizado.
 * El servidor crea todos o ninguno.
 */
export function ModalAgregarInsumos({ sedeId, insumos, onCerrar, onGuardado }) {
  const [catalogo, setCatalogo] = useState(null);
  const [pestana, setPestana] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [marcados, setMarcados] = useState([]); // claves del catálogo
  const [valores, setValores] = useState({}); // clave -> { unidad, stock, minimo }
  const [otros, setOtros] = useState([]); // [{ clave, nombre, categoria, unidad, stock, minimo }]
  const [todos, setTodos] = useState({}); // categoría -> { stock, minimo }
  const [errores, setErrores] = useState({});
  const [confirmando, setConfirmando] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let vigente = true;
    inventarioService
      .catalogo()
      .then((datos) => {
        if (!vigente) return;
        setCatalogo(datos.categorias);
        setPestana(datos.categorias[0]?.nombre || OTRO);
      })
      .catch((e) => {
        if (!vigente) return;
        setCatalogo([]);
        setPestana(OTRO);
        setError(getErrorMessage(e));
      });
    return () => {
      vigente = false;
    };
  }, []);

  const registrados = useMemo(() => nombresRegistrados(insumos), [insumos]);
  const hayBusqueda = normalizarNombre(busqueda) !== "";
  const visibles = useMemo(() => {
    if (!catalogo) return [];
    if (hayBusqueda) return filtrarCatalogo(catalogo, busqueda);
    return catalogo.filter((c) => c.nombre === pestana);
  }, [catalogo, busqueda, hayBusqueda, pestana]);

  const unidadDe = (clave, item) => valores[clave]?.unidad ?? item.unidad;
  const alternar = (categoria, item) => {
    const clave = claveItem(categoria, item.nombre);
    setConfirmando(false);
    setMarcados((prev) => (prev.includes(clave) ? prev.filter((k) => k !== clave) : [...prev, clave]));
    setValores((v) => (v[clave] ? v : { ...v, [clave]: { unidad: item.unidad, stock: "", minimo: "" } }));
  };
  const cambiar = (clave, campo, valor) => {
    setValores((v) => ({ ...v, [clave]: { ...v[clave], [campo]: valor } }));
    setErrores((e) => ({ ...e, [clave]: undefined }));
  };
  const cambiarOtro = (clave, campo, valor) => {
    setOtros((lista) => lista.map((o) => (o.clave === clave ? { ...o, [campo]: valor } : o)));
    setErrores((e) => ({ ...e, [clave]: undefined }));
  };
  const agregarOtro = () => setOtros((l) => [...l, { clave: `otro-${Date.now()}-${l.length}`, nombre: "", categoria: "", unidad: "UNIDAD", stock: "", minimo: "" }]);

  // Filas a crear: las marcadas del catálogo (con su categoría) y los insumos personalizados.
  const filas = useMemo(() => {
    const delCatalogo = [];
    (catalogo || []).forEach((c) =>
      c.items.forEach((item) => {
        const clave = claveItem(c.nombre, item.nombre);
        if (marcados.includes(clave) && !registrados.has(normalizarNombre(item.nombre))) {
          const v = valores[clave] || {};
          delCatalogo.push({ clave, nombre: item.nombre, categoria: c.nombre, unidad: v.unidad ?? item.unidad, stock: v.stock ?? "", minimo: v.minimo ?? "", costo: v.costo ?? "" });
        }
      })
    );
    return [...delCatalogo, ...otros];
  }, [catalogo, marcados, valores, otros, registrados]);

  const aplicarTodos = (categoria, items) => {
    const t = todos[categoria] || {};
    const claves = items.map((i) => claveItem(categoria, i.nombre)).filter((k) => marcados.includes(k));
    setValores((v) => aplicarATodosCategoria(v, claves, t));
  };

  const revisar = (e) => {
    e.preventDefault();
    const nuevos = validarLote(filas, insumos);
    setErrores(nuevos);
    const primera = filas.find((f) => nuevos[f.clave]);
    if (primera) {
      // Lleva a la pestaña con el primer error para que se vea qué corregir.
      setBusqueda("");
      setPestana(primera.categoria && !primera.clave.startsWith("otro-") ? primera.categoria : OTRO);
      setError("Revisa los campos marcados en rojo antes de continuar.");
      return;
    }
    setError("");
    if (filas.length > 0) setConfirmando(true);
  };

  const crear = async () => {
    setGuardando(true);
    setError("");
    try {
      const resultado = await inventarioService.crearLote(armarCuerpoLote(filas, sedeId));
      onGuardado(mensajeResultadoLote(resultado.insumos_creados));
    } catch (err) {
      setConfirmando(false);
      setError(getErrorMessage(err));
    } finally {
      setGuardando(false);
    }
  };

  const conteoPorCategoria = (nombre) => marcados.filter((k) => k.startsWith(`${nombre}|`)).length;
  const enOtro = pestana === OTRO && !hayBusqueda;

  return (
    <Modal open onClose={() => !guardando && onCerrar()} title="Agregar insumos" ancho="max-w-5xl">
      <form onSubmit={revisar} noValidate className="space-y-5 [&_input]:text-base [&_label]:text-base [&_select]:text-base" data-agregar-insumos>
        <p className="text-base text-brand-muted">Elige de la lista y completa solo las cantidades. La unidad ya viene cargada, aunque puedes cambiarla.</p>
        {error && <Alert variant="error">{error}</Alert>}

        {!catalogo ? (
          <p className="flex items-center gap-2 text-base text-brand-muted"><Spinner size="sm" /> Cargando catálogo…</p>
        ) : (
          <>
            <label className="block text-base font-semibold text-brand-ink">
              Buscar en el catálogo
              <span className="relative mt-1 block">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-muted" aria-hidden="true" />
                <Input type="search" className="min-h-11 pl-10 text-base" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Ej. pollo, ají, aceite" disabled={confirmando} />
              </span>
            </label>

            {!hayBusqueda && (
              <div role="tablist" aria-label="Categorías de insumos" className="flex flex-wrap gap-2">
                {[...catalogo.map((c) => c.nombre), OTRO].map((nombre) => {
                  const activa = pestana === nombre;
                  const cantidad = nombre === OTRO ? otros.length : conteoPorCategoria(nombre);
                  return (
                    <button
                      key={nombre}
                      type="button"
                      role="tab"
                      aria-selected={activa}
                      disabled={confirmando}
                      onClick={() => setPestana(nombre)}
                      className={cn(
                        "min-h-11 rounded-full border-2 px-4 text-base font-semibold transition-colors focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold",
                        activa ? "border-brand-brick bg-brand-cream text-brand-ink" : "border-brand-line bg-brand-surface text-brand-muted hover:bg-brand-cream"
                      )}
                    >
                      {nombre === OTRO ? "Otro insumo" : nombre}
                      {cantidad > 0 && <span className="ml-2 rounded-full bg-brand-brick px-2 py-0.5 text-sm font-bold text-white">{cantidad}</span>}
                    </button>
                  );
                })}
              </div>
            )}

            {hayBusqueda && visibles.length === 0 && (
              <Alert variant="info">No hay insumos con ese nombre en el catálogo. Puedes agregarlo en «Otro insumo».</Alert>
            )}

            {visibles.map((categoria) => (
              <section key={categoria.nombre} aria-label={categoria.nombre} className="space-y-3" data-categoria-catalogo={categoria.nombre}>
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <h3 className="font-display text-xl font-extrabold text-brand-ink">{categoria.nombre}</h3>
                  <div className="flex flex-wrap items-end gap-2">
                    <label className="block text-sm font-semibold text-brand-ink">
                      Stock inicial
                      <Input type="number" inputMode="decimal" min="0" step="0.001" className="mt-1 min-h-11 w-28 text-base" value={todos[categoria.nombre]?.stock ?? ""} onChange={(e) => setTodos((t) => ({ ...t, [categoria.nombre]: { ...t[categoria.nombre], stock: e.target.value } }))} disabled={confirmando} />
                    </label>
                    <label className="block text-sm font-semibold text-brand-ink">
                      Stock mínimo
                      <Input type="number" inputMode="decimal" min="0" step="0.001" className="mt-1 min-h-11 w-28 text-base" value={todos[categoria.nombre]?.minimo ?? ""} onChange={(e) => setTodos((t) => ({ ...t, [categoria.nombre]: { ...t[categoria.nombre], minimo: e.target.value } }))} disabled={confirmando} />
                    </label>
                    <Button type="button" variant="outline" className="min-h-11 border-2" disabled={confirmando || conteoPorCategoria(categoria.nombre) === 0} onClick={() => aplicarTodos(categoria.nombre, categoria.items)}>
                      Aplicar a todos
                    </Button>
                  </div>
                </div>
                <ul className="divide-y divide-brand-line rounded-xl border border-brand-line">
                  {categoria.items.map((item) => {
                    const clave = claveItem(categoria.nombre, item.nombre);
                    const registrado = registrados.has(normalizarNombre(item.nombre));
                    const marcado = !registrado && marcados.includes(clave);
                    return (
                      <li key={clave} data-insumo-catalogo={item.nombre} className={cn(FILA, registrado && "bg-brand-cream")}>
                        <div className="min-w-0">
                          <label className="flex min-h-11 items-center gap-3 text-base font-semibold text-brand-ink">
                            <input type="checkbox" className="h-5 w-5 shrink-0" checked={marcado} disabled={registrado || confirmando} onChange={() => alternar(categoria.nombre, item)} />
                            <span className="min-w-0 break-words">{item.nombre}</span>
                          </label>
                          {registrado && <Badge variant="default">Ya registrado</Badge>}
                        </div>
                        {marcado && (
                          <>
                            <CampoUnidad valor={unidadDe(clave, item)} onCambio={(v) => cambiar(clave, "unidad", v)} deshabilitado={confirmando} nombre={item.nombre} />
                            <CampoNumero etiqueta="Stock inicial" valor={valores[clave]?.stock} onCambio={(v) => cambiar(clave, "stock", v)} error={errores[clave]?.stock} deshabilitado={confirmando} nombre={item.nombre} />
                            <CampoNumero etiqueta="Stock mínimo" valor={valores[clave]?.minimo} onCambio={(v) => cambiar(clave, "minimo", v)} error={errores[clave]?.minimo} deshabilitado={confirmando} nombre={item.nombre} />
                            <CampoCosto compacto valor={valores[clave]?.costo} onCambio={(v) => cambiar(clave, "costo", v)} error={errores[clave]?.costo} deshabilitado={confirmando} nombre={item.nombre} />
                          </>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}

            {enOtro && (
              <section aria-label="Otro insumo" className="space-y-3" data-categoria-catalogo="otro">
                <h3 className="font-display text-xl font-extrabold text-brand-ink">Otro insumo</h3>
                <p className="text-base text-brand-muted">Para algo que no está en el catálogo. No se aceptan nombres repetidos, aunque cambien las tildes o las mayúsculas.</p>
                {otros.length > 0 && (
                  <ul className="divide-y divide-brand-line rounded-xl border border-brand-line">
                    {otros.map((o) => (
                      <li key={o.clave} className="grid gap-3 p-3 sm:grid-cols-[minmax(0,1fr)_11rem_9rem_7rem_7rem_9rem_auto] sm:items-start" data-insumo-personalizado>
                        <label className="block text-sm font-semibold text-brand-ink">
                          Nombre
                          <Input className={CAMPO} maxLength={80} value={o.nombre} onChange={(e) => cambiarOtro(o.clave, "nombre", e.target.value)} error={errores[o.clave]?.nombre} disabled={confirmando} />
                          {errores[o.clave]?.nombre && <span className="mt-1 block text-sm text-brand-error" role="alert">{errores[o.clave].nombre}</span>}
                        </label>
                        <label className="block text-sm font-semibold text-brand-ink">
                          Categoría
                          <Select className={CAMPO} value={o.categoria} onChange={(e) => cambiarOtro(o.clave, "categoria", e.target.value)} disabled={confirmando}>
                            <option value="">Sin categoría</option>
                            {catalogo.map((c) => (
                              <option key={c.nombre} value={c.nombre}>{c.nombre}</option>
                            ))}
                          </Select>
                        </label>
                        <CampoUnidad valor={o.unidad} onCambio={(v) => cambiarOtro(o.clave, "unidad", v)} deshabilitado={confirmando} nombre={o.nombre || "otro insumo"} />
                        <CampoNumero etiqueta="Stock inicial" valor={o.stock} onCambio={(v) => cambiarOtro(o.clave, "stock", v)} error={errores[o.clave]?.stock} deshabilitado={confirmando} nombre={o.nombre || "otro insumo"} />
                        <CampoNumero etiqueta="Stock mínimo" valor={o.minimo} onCambio={(v) => cambiarOtro(o.clave, "minimo", v)} error={errores[o.clave]?.minimo} deshabilitado={confirmando} nombre={o.nombre || "otro insumo"} />
                        <CampoCosto compacto valor={o.costo} onCambio={(v) => cambiarOtro(o.clave, "costo", v)} error={errores[o.clave]?.costo} deshabilitado={confirmando} nombre={o.nombre || "otro insumo"} />
                        <Button type="button" variant="ghost" className="min-h-11 self-end text-brand-error" aria-label={`Quitar ${o.nombre || "insumo personalizado"}`} disabled={confirmando} onClick={() => setOtros((l) => l.filter((x) => x.clave !== o.clave))}>
                          <Trash2 className="h-4 w-4" aria-hidden="true" />
                        </Button>
                      </li>
                    ))}
                  </ul>
                )}
                <Button type="button" variant="outline" className="min-h-11 border-2" disabled={confirmando} onClick={agregarOtro}>
                  <Plus className="h-4 w-4" aria-hidden="true" /> Añadir otro insumo
                </Button>
              </section>
            )}

            <p className="text-base font-semibold text-brand-ink" data-total-seleccion>
              {filas.length === 0 ? "Aún no marcaste ningún insumo." : filas.length === 1 ? "1 insumo para crear." : `${filas.length} insumos para crear.`}
            </p>

            {confirmando ? (
              <div className="space-y-3 rounded-xl border-2 border-brand-gold bg-brand-surface p-4" data-confirmar-agregar-insumos>
                <p className="text-base font-semibold text-brand-ink">
                  Se crearán {filas.length} {filas.length === 1 ? "insumo" : "insumos"}: {filas.slice(0, 6).map((f) => f.nombre).join(", ")}
                  {filas.length > 6 ? ` y ${filas.length - 6} más` : ""}.
                </p>
                <div className="flex flex-col gap-2 sm:flex-row">
                  <Button type="button" variant="orange" className="min-h-12 flex-1 font-bold" disabled={guardando} onClick={crear}>
                    {guardando ? <Spinner size="sm" /> : "Confirmar y crear"}
                  </Button>
                  <Button type="button" variant="outline" className="min-h-12 flex-1 border-2" disabled={guardando} onClick={() => setConfirmando(false)}>
                    Volver
                  </Button>
                </div>
              </div>
            ) : (
              <Button type="submit" variant="orange" className="min-h-12 w-full text-base font-bold" disabled={filas.length === 0}>
                Crear insumos
              </Button>
            )}
          </>
        )}
      </form>
    </Modal>
  );
}
