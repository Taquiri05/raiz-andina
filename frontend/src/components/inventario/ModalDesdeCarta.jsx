import { useEffect, useMemo, useRef, useState } from "react";
import { inventarioService } from "@/services/inventarioService";
import { categoriaService } from "@/services/categoriaService";
import { getErrorMessage } from "@/services/api";
import { pareceCategoriaBebida } from "@/utils/catalogoInsumos";
import {
  ESTADO_CARTA,
  UNIDADES_CARTA,
  aplicarATodos,
  armarCuerpo,
  cambiarUnidad,
  estadoEfectivo,
  gruposSeleccionados,
  mensajeResultado,
  resumenCreacion,
  seleccionInicial,
  seleccionable,
  stockDeGrupo,
  validarSeleccion,
  valorInicial,
  claveGrupo,
} from "@/utils/desdeCarta";
import { Modal } from "@/components/admin/AdminCards";
import { CampoCosto } from "@/components/inventario/CampoCosto";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert, Spinner } from "@/components/ui/Spinner";

const VARIANTE = { SIN_CONTROL: "default", CON_RECETA: "info", INSUMO_EXISTENTE: "warning" };
const CAMPO = "mt-1 min-h-11 text-base";
const ETIQUETA = "block text-sm font-semibold text-brand-ink";

const sufijo = (unidad) => (unidad === "L" ? "L" : "unidades");
const paso = (unidad) => (unidad === "L" ? "0.001" : "1");

/**
 * «Agregar desde la carta»: para productos que se venden tal cual (botella, lata) o bebidas preparadas en litros.
 * Propone las categorías de bebidas; cada producto elige «Unidad» o «Litros». En litros el insumo se nombra sin el
 * tamaño, así «Chicha morada (vaso)» y «Chicha morada (jarra)» comparten un solo insumo. El servidor lo hace todo o nada.
 */
export function ModalDesdeCarta({ sedeId, onCerrar, onGuardado }) {
  const [categorias, setCategorias] = useState(null);
  const [catIds, setCatIds] = useState(null); // null = aún no se proponen las categorías
  const [productos, setProductos] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [ids, setIds] = useState([]);
  const [valores, setValores] = useState({}); // por producto: { unidad, cantidad }
  const [stocks, setStocks] = useState({}); // por insumo (grupo): { stock, minimo }
  const [todos, setTodos] = useState({ stock: "", minimo: "" });
  const [errores, setErrores] = useState({});
  const [confirmando, setConfirmando] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState("");
  const previosRef = useRef([]);

  useEffect(() => {
    let vigente = true;
    categoriaService
      .listar(sedeId)
      .then((lista) => {
        if (!vigente) return;
        const activas = lista.filter((c) => c.activo !== false);
        setCategorias(activas);
        setCatIds(activas.filter((c) => pareceCategoriaBebida(c.nombre)).map((c) => c.id));
      })
      .catch((e) => {
        if (!vigente) return;
        setCategorias([]);
        setCatIds([]);
        setError(getErrorMessage(e));
      });
    return () => {
      vigente = false;
    };
  }, [sedeId]);

  // Al marcar o desmarcar categorías se vuelven a pedir los productos; lo ya escrito de los que siguen se conserva.
  useEffect(() => {
    if (catIds === null) return undefined;
    if (catIds.length === 0) {
      setProductos([]);
      setIds([]);
      previosRef.current = [];
      return undefined;
    }
    let vigente = true;
    setCargando(true);
    setError("");
    setConfirmando(false);
    inventarioService
      .productosDesdeCarta(catIds, sedeId)
      .then((datos) => {
        if (!vigente) return;
        const previos = new Set(previosRef.current);
        const lista = datos.productos;
        previosRef.current = lista.map((p) => p.id);
        setProductos(lista);
        setIds((prev) => [...prev.filter((id) => lista.some((p) => p.id === id)), ...seleccionInicial(lista).filter((id) => !previos.has(id))]);
        setValores((prev) => Object.fromEntries(lista.map((p) => [p.id, prev[p.id] ?? valorInicial(p)])));
      })
      .catch((e) => vigente && setError(getErrorMessage(e)))
      .finally(() => vigente && setCargando(false));
    return () => {
      vigente = false;
    };
  }, [catIds, sedeId]);

  const alternarCategoria = (id) => setCatIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  const grupos = useMemo(() => (productos ? gruposSeleccionados(productos, ids, valores) : []), [productos, ids, valores]);
  const resumen = useMemo(() => resumenCreacion(grupos), [grupos]);
  const liderDe = useMemo(() => new Map(grupos.map((g) => [g.clave, g.productos[0].id])), [grupos]);
  const nombresCategoria = useMemo(() => new Map((categorias || []).map((c) => [c.id, c.nombre])), [categorias]);
  const hayNoBebidas = (categorias || []).some((c) => (catIds || []).includes(c.id) && !pareceCategoriaBebida(c.nombre));
  const disponibles = (productos || []).filter(seleccionable).length;

  const marcarTodos = (marcar) => setIds(marcar ? seleccionInicial(productos) : []);
  const alternar = (id) => setIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  const cambiarUnidadDe = (producto, unidad) => {
    setValores((v) => cambiarUnidad(v, producto, unidad));
    setErrores({});
  };
  const cambiarCantidad = (id, cantidad) => {
    setValores((v) => ({ ...v, [id]: { ...v[id], cantidad } }));
    setErrores((e) => ({ ...e, [`p:${id}`]: undefined }));
  };
  const cambiarStock = (grupo, campo, valor) => {
    setStocks((s) => ({ ...s, [grupo.clave]: { ...stockDeGrupo(grupo, s), [campo]: valor } }));
    setErrores((e) => ({ ...e, [`g:${grupo.clave}`]: undefined }));
  };

  const revisar = (e) => {
    e.preventDefault();
    const nuevos = validarSeleccion(grupos, stocks, valores);
    setErrores(nuevos);
    if (Object.keys(nuevos).length === 0 && ids.length > 0) setConfirmando(true);
  };

  const crear = async () => {
    setGuardando(true);
    setError("");
    try {
      const cuerpo = armarCuerpo(productos, ids, valores, stocks);
      const resultado = await inventarioService.crearDesdeCarta({ ...cuerpo, ...(sedeId ? { sede_id: sedeId } : {}) });
      onGuardado(mensajeResultado(resultado));
    } catch (err) {
      setConfirmando(false);
      setError(getErrorMessage(err));
    } finally {
      setGuardando(false);
    }
  };

  const grupoDe = (producto) => {
    const unidad = valores[producto.id]?.unidad ?? valorInicial(producto).unidad;
    return grupos.find((g) => g.clave === claveGrupo(producto, unidad));
  };

  return (
    <Modal open onClose={() => !guardando && onCerrar()} title="Agregar desde la carta" ancho="max-w-4xl">
      <form onSubmit={revisar} noValidate className="space-y-5 [&_input]:text-base [&_label]:text-base [&_select]:text-base" data-desde-carta>
        <p className="text-base text-brand-muted">
          Ideal para productos que se venden tal cual, como gaseosas y agua. Elige <strong>Unidad</strong> para botellas o latas y <strong>Litros</strong> para bebidas preparadas, como la chicha.
        </p>
        {error && <Alert variant="error">{error}</Alert>}

        <fieldset className="space-y-2" disabled={!categorias || confirmando} data-categorias-carta>
          <legend className="text-base font-semibold text-brand-ink">Categorías de la carta</legend>
          {!categorias && <p className="flex items-center gap-2 text-base text-brand-muted"><Spinner size="sm" /> Cargando categorías…</p>}
          {categorias && categorias.length === 0 && <p className="text-base text-brand-muted">Esta sede no tiene categorías activas.</p>}
          <div className="grid gap-x-4 sm:grid-cols-2">
            {(categorias || []).map((c) => (
              <label key={c.id} className="flex min-h-11 items-center gap-3 text-base font-semibold text-brand-ink">
                <input type="checkbox" className="h-5 w-5 shrink-0" checked={(catIds || []).includes(c.id)} onChange={() => alternarCategoria(c.id)} />
                <span className="min-w-0 break-words">{c.nombre}</span>
              </label>
            ))}
          </div>
        </fieldset>

        {hayNoBebidas && (
          <Alert variant="warning" data-aviso-platos-preparados>
            Esta función es para productos que se venden tal cual, como gaseosas y agua. Para platos preparados registra sus ingredientes y arma la receta.
          </Alert>
        )}

        {cargando && <p className="flex items-center gap-2 text-base text-brand-muted"><Spinner size="sm" /> Cargando productos…</p>}
        {catIds && catIds.length === 0 && categorias && categorias.length > 0 && <Alert variant="info">Marca al menos una categoría para ver sus productos.</Alert>}
        {productos && productos.length === 0 && catIds && catIds.length > 0 && !cargando && <Alert variant="info">Las categorías elegidas no tienen productos activos.</Alert>}

        {productos && productos.length > 0 && (
          <>
            <div className="grid items-end gap-3 rounded-xl border border-brand-line bg-brand-cream p-4 sm:grid-cols-[1fr_1fr_auto]">
              <label className="block text-base font-semibold text-brand-ink">
                Stock inicial para todos
                <Input type="number" inputMode="decimal" min="0" step="0.001" className={CAMPO} value={todos.stock} onChange={(e) => setTodos((t) => ({ ...t, stock: e.target.value }))} disabled={confirmando} />
              </label>
              <label className="block text-base font-semibold text-brand-ink">
                Stock mínimo para todos
                <Input type="number" inputMode="decimal" min="0" step="0.001" className={CAMPO} value={todos.minimo} onChange={(e) => setTodos((t) => ({ ...t, minimo: e.target.value }))} disabled={confirmando} />
              </label>
              <Button type="button" variant="outline" className="min-h-11 border-2" disabled={confirmando || grupos.length === 0} onClick={() => setStocks((s) => aplicarATodos(s, grupos, todos))}>
                Aplicar a todos
              </Button>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-base font-semibold text-brand-ink">{ids.length} de {disponibles} seleccionados</p>
              <div className="flex gap-2">
                <Button type="button" variant="ghost" className="min-h-11" disabled={confirmando} onClick={() => marcarTodos(true)}>Marcar todos</Button>
                <Button type="button" variant="ghost" className="min-h-11" disabled={confirmando} onClick={() => marcarTodos(false)}>Quitar todos</Button>
              </div>
            </div>

            {[...new Set(productos.map((p) => p.categoria_id))].map((categoriaId) => (
              <section key={categoriaId} aria-label={`Productos de ${nombresCategoria.get(categoriaId) ?? "la categoría"}`} className="space-y-2">
                <h4 className="font-display text-lg font-extrabold text-brand-ink">{nombresCategoria.get(categoriaId)}</h4>
                <ul className="divide-y divide-brand-line rounded-xl border border-brand-line">
                  {productos.filter((p) => p.categoria_id === categoriaId).map((p) => {
                    const marcado = ids.includes(p.id);
                    const bloqueado = !seleccionable(p);
                    const unidad = valores[p.id]?.unidad ?? valorInicial(p).unidad;
                    const estado = estadoEfectivo(p, unidad);
                    const grupo = marcado && !bloqueado ? grupoDe(p) : null;
                    const lider = grupo && liderDe.get(grupo.clave) === p.id;
                    const stock = grupo ? stockDeGrupo(grupo, stocks) : null;
                    const errGrupo = grupo ? errores[`g:${grupo.clave}`] : null;
                    const errProducto = errores[`p:${p.id}`];
                    return (
                      <li key={p.id} data-producto-carta={p.nombre} className="space-y-3 p-3">
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                          <label className="flex min-h-11 min-w-0 items-center gap-3 text-base font-semibold text-brand-ink">
                            <input type="checkbox" className="h-5 w-5 shrink-0" checked={marcado} disabled={bloqueado || confirmando} onChange={() => alternar(p.id)} />
                            <span className="min-w-0 break-words">{p.nombre}</span>
                          </label>
                          <Badge variant={VARIANTE[estado]}>{ESTADO_CARTA[estado]}</Badge>
                        </div>
                        {grupo && (
                          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                            <label className={ETIQUETA}>
                              Unidad
                              <Select className={CAMPO} value={unidad} onChange={(e) => cambiarUnidadDe(p, e.target.value)} disabled={confirmando} aria-label={"Unidad de " + p.nombre}>
                                {UNIDADES_CARTA.map((u) => (
                                  <option key={u.valor} value={u.valor}>{u.etiqueta}</option>
                                ))}
                              </Select>
                            </label>
                            <label className={ETIQUETA}>
                              Cantidad en la receta ({sufijo(unidad)})
                              <Input type="number" inputMode="decimal" min="0" step="0.001" className={CAMPO} value={valores[p.id]?.cantidad ?? ""} onChange={(e) => cambiarCantidad(p.id, e.target.value)} error={errProducto?.cantidad} disabled={confirmando} aria-label={"Cantidad en la receta de " + p.nombre} />
                              {errProducto?.cantidad && <span className="mt-1 block text-sm text-brand-error" role="alert">{errProducto.cantidad}</span>}
                            </label>
                            {lider ? (
                              <>
                                <label className={ETIQUETA}>
                                  {grupo.existente ? "Stock a sumar" : "Stock inicial"} ({sufijo(unidad)})
                                  <Input type="number" inputMode="decimal" min="0" step={paso(unidad)} className={CAMPO} value={stock.stock} onChange={(e) => cambiarStock(grupo, "stock", e.target.value)} error={errGrupo?.stock} disabled={confirmando} aria-label={"Stock inicial de " + grupo.nombre} />
                                  {errGrupo?.stock && <span className="mt-1 block text-sm text-brand-error" role="alert">{errGrupo.stock}</span>}
                                </label>
                                <label className={ETIQUETA}>
                                  Stock mínimo ({sufijo(unidad)})
                                  <Input type="number" inputMode="decimal" min="0" step={paso(unidad)} className={CAMPO} value={stock.minimo} onChange={(e) => cambiarStock(grupo, "minimo", e.target.value)} error={errGrupo?.minimo} disabled={confirmando || Boolean(grupo.existente)} aria-label={"Stock mínimo de " + grupo.nombre} />
                                  {errGrupo?.minimo && <span className="mt-1 block text-sm text-brand-error" role="alert">{errGrupo.minimo}</span>}
                                </label>
                                <CampoCosto compacto valor={stock.costo} onCambio={(v) => cambiarStock(grupo, "costo", v)} error={errGrupo?.costo} deshabilitado={confirmando} nombre={grupo.nombre} className="sm:col-span-2 lg:col-span-1" />
                              </>
                            ) : (
                              <p className="text-sm text-brand-muted sm:col-span-2" data-grupo-insumo={grupo.nombre}>
                                Comparte el insumo «{grupo.nombre}»: el stock se indica una sola vez.
                              </p>
                            )}
                            {lider && (
                              <p className="text-sm text-brand-muted sm:col-span-2 lg:col-span-4" data-grupo-insumo={grupo.nombre}>
                                {grupo.existente ? `Se vinculará al insumo existente «${grupo.nombre}»; el stock indicado se suma.` : `Se creará el insumo «${grupo.nombre}» en ${unidad === "L" ? "litros" : "unidades"}, categoría Bebidas.`}
                                {grupo.productos.length > 1 && ` Lo usan ${grupo.productos.length} productos.`}
                              </p>
                            )}
                          </div>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}

            {confirmando ? (
              <div className="space-y-3 rounded-xl border-2 border-brand-gold bg-brand-surface p-4" data-confirmar-desde-carta>
                <p className="text-base font-semibold text-brand-ink">
                  Se crearán {resumen.crear} {resumen.crear === 1 ? "insumo" : "insumos"}
                  {resumen.vincular > 0 && " y se vincularán " + resumen.vincular + " ya existentes"} con {resumen.recetas} {resumen.recetas === 1 ? "receta" : "recetas"}. No se borra nada.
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
              <Button type="submit" variant="orange" className="min-h-12 w-full text-base font-bold" disabled={ids.length === 0}>
                Crear insumos y recetas
              </Button>
            )}
          </>
        )}
      </form>
    </Modal>
  );
}
