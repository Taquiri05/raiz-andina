import { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, Search, Settings2, Trash2, UtensilsCrossed } from "lucide-react";
import { inventarioService } from "@/services/inventarioService";
import { getErrorMessage } from "@/services/api";
import { cantidadConUnidad, capacidadDeReceta, simboloUnidad } from "@/utils/inventario";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { FormField } from "@/components/ui/Label";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert, EmptyState, Spinner } from "@/components/ui/Spinner";
import { agruparPorCategoria } from "@/utils/catalogoInsumos";
import { cn } from "@/lib/utils";

/**
 * Recetas por producto: lista de productos con su estado («Con receta» / «Sin receta»), y al elegir uno, los insumos que
 * consume por plato. Indica cuántos platos alcanzan con el stock actual o si quedaría agotado.
 */
export function RecetaProducto({ productos, insumos, onCambio }) {
  const [busqueda, setBusqueda] = useState("");
  const [seleccionado, setSeleccionado] = useState(null);
  const [recetas, setRecetas] = useState({}); // productoId -> cantidad de ingredientes
  const [revisando, setRevisando] = useState(true);
  const [ingredientes, setIngredientes] = useState([]);
  const [cargandoReceta, setCargandoReceta] = useState(false);
  const [nuevo, setNuevo] = useState({ insumo_id: "", cantidad: "" });
  const [errorCampo, setErrorCampo] = useState("");
  const [error, setError] = useState("");
  const [exito, setExito] = useState("");
  const [guardando, setGuardando] = useState(false);

  // Una consulta por producto para saber cuáles tienen receta; no bloquea el resto de la pestaña.
  useEffect(() => {
    let vigente = true;
    setRevisando(true);
    Promise.allSettled(productos.map((p) => inventarioService.obtenerReceta(p.id))).then((resultados) => {
      if (!vigente) return;
      const mapa = {};
      resultados.forEach((r, i) => {
        if (r.status === "fulfilled") mapa[productos[i].id] = r.value.ingredientes.length;
      });
      setRecetas(mapa);
      setRevisando(false);
    });
    return () => {
      vigente = false;
    };
  }, [productos]);

  const elegir = useCallback(async (producto) => {
    setSeleccionado(producto);
    setIngredientes([]);
    setError("");
    setExito("");
    setErrorCampo("");
    setNuevo({ insumo_id: "", cantidad: "" });
    setCargandoReceta(true);
    try {
      const receta = await inventarioService.obtenerReceta(producto.id);
      setIngredientes(receta.ingredientes.map((f) => ({ insumo_id: String(f.insumo_id), cantidad: String(f.cantidad) })));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargandoReceta(false);
    }
  }, []);

  const visibles = useMemo(() => {
    const texto = busqueda.trim().toLowerCase();
    return productos.filter((p) => !texto || p.nombre.toLowerCase().includes(texto));
  }, [productos, busqueda]);

  const insumoPorId = (id) => insumos.find((i) => i.id === Number(id));
  const capacidad = capacidadDeReceta(ingredientes, insumos);

  const agregar = () => {
    if (!nuevo.insumo_id) return setErrorCampo("Elige un insumo.");
    if (!(Number(nuevo.cantidad) > 0)) return setErrorCampo("Indica cuánto consume un plato (mayor que 0).");
    if (ingredientes.some((f) => f.insumo_id === nuevo.insumo_id)) return setErrorCampo("El insumo ya está incluido en esta receta.");
    setErrorCampo("");
    setIngredientes((prev) => [...prev, nuevo]);
    setNuevo({ insumo_id: "", cantidad: "" });
  };

  const guardar = async () => {
    setGuardando(true);
    setError("");
    setExito("");
    try {
      await inventarioService.guardarReceta(seleccionado.id, ingredientes.map((f) => ({ ...f, insumo_id: Number(f.insumo_id) })));
      setRecetas((r) => ({ ...r, [seleccionado.id]: ingredientes.length }));
      setExito("Receta actualizada. La disponibilidad se recalculó.");
      onCambio?.();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setGuardando(false);
    }
  };

  const insumoActual = nuevo.insumo_id ? insumoPorId(nuevo.insumo_id) : null;

  return (
    <section aria-labelledby="recetas-heading" className="space-y-4">
      <h3 id="recetas-heading" className="flex items-center gap-2 font-display text-2xl font-extrabold text-brand-ink">
        <Settings2 className="h-6 w-6 text-brand-orange" aria-hidden="true" /> Receta de producto
      </h3>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]">
        <Card>
          <CardContent className="space-y-3 p-4">
            <label className="block text-base font-semibold text-brand-ink">
              Buscar producto
              <span className="relative mt-1 block">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-muted" aria-hidden="true" />
                <Input type="search" className="min-h-11 pl-10 text-base" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Nombre del plato" />
              </span>
            </label>
            {revisando && <p className="flex items-center gap-2 text-sm text-brand-muted"><Spinner size="sm" /> Revisando recetas…</p>}
            <ul className="max-h-80 space-y-1 overflow-y-auto" aria-label="Productos">
              {visibles.length === 0 && <li className="py-4 text-center text-base text-brand-muted">No hay productos con ese nombre.</li>}
              {visibles.map((p) => {
                const tiene = recetas[p.id] > 0;
                const activo = seleccionado?.id === p.id;
                return (
                  <li key={p.id}>
                    <button
                      type="button"
                      aria-pressed={activo}
                      onClick={() => elegir(p)}
                      className={cn(
                        "flex min-h-12 w-full items-center justify-between gap-2 rounded-lg border-2 px-3 py-2 text-left text-base font-semibold transition-colors focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold",
                        activo ? "border-brand-brick bg-brand-cream" : "border-transparent hover:bg-brand-cream"
                      )}
                    >
                      <span className="min-w-0 break-words text-brand-ink">{p.nombre}</span>
                      {recetas[p.id] !== undefined && (
                        <Badge variant={tiene ? "success" : "default"} className="shrink-0">{tiene ? "Con receta" : "Sin receta"}</Badge>
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-4 p-5">
            {!seleccionado ? (
              <EmptyState icon={UtensilsCrossed} title="Elige un producto" description="Verás los insumos que consume cada plato y para cuántos alcanza." />
            ) : (
              <>
                <h4 className="font-display text-xl font-extrabold text-brand-ink">{seleccionado.nombre}</h4>
                {error && <Alert variant="error">{error}</Alert>}
                {exito && <Alert variant="success">{exito}</Alert>}
                {cargandoReceta ? (
                  <div className="flex justify-center py-6"><Spinner label="Cargando la receta" /></div>
                ) : (
                  <>
                    {ingredientes.length === 0 ? (
                      <p className="rounded-lg bg-brand-cream px-3 py-3 text-base font-medium text-brand-ink">Este producto aún no tiene receta. Agrega los insumos que consume cada plato.</p>
                    ) : (
                      <ul className="divide-y divide-brand-line rounded-xl border border-brand-line" aria-label="Ingredientes de la receta">
                        {ingredientes.map((fila) => {
                          const insumo = insumoPorId(fila.insumo_id);
                          return (
                            <li key={fila.insumo_id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-base">
                              <span className="min-w-0 break-words font-semibold text-brand-ink">{insumo?.nombre || "Insumo"}</span>
                              <span className="flex items-center gap-2">
                                <span className="font-medium text-brand-muted">{cantidadConUnidad(fila.cantidad, insumo?.unidad)} por plato</span>
                                <Button variant="ghost" size="sm" className="min-h-11 text-brand-error" aria-label={`Quitar ${insumo?.nombre || "insumo"} de la receta`}
                                  onClick={() => setIngredientes((prev) => prev.filter((f) => f.insumo_id !== fila.insumo_id))}>
                                  <Trash2 className="h-4 w-4" aria-hidden="true" /> Quitar
                                </Button>
                              </span>
                            </li>
                          );
                        })}
                      </ul>
                    )}

                    {capacidad.platos !== null && (
                      <p
                        className={cn("rounded-lg px-3 py-3 text-base font-bold", capacidad.platos === 0 ? "border-2 border-brand-error text-brand-error" : "bg-brand-cream text-brand-ink")}
                        data-capacidad-receta
                      >
                        {capacidad.platos === 0
                          ? `Quedaría agotado: no alcanza el stock de ${capacidad.limitante?.nombre}.`
                          : `Con el stock actual alcanza para ${capacidad.platos} ${capacidad.platos === 1 ? "plato" : "platos"} (limita: ${capacidad.limitante?.nombre}).`}
                      </p>
                    )}

                    <div className="grid items-end gap-3 sm:grid-cols-[1fr_11rem_auto]">
                      <FormField label="Insumo">
                        <Select className="min-h-12 text-base" value={nuevo.insumo_id} onChange={(e) => setNuevo((p) => ({ ...p, insumo_id: e.target.value }))}>
                          <option value="">Elige un insumo</option>
                          {agruparPorCategoria(insumos.filter((i) => i.activo)).map((grupo) => (
                            <optgroup key={grupo.categoria} label={grupo.categoria}>
                              {grupo.insumos.map((i) => (
                                <option key={i.id} value={i.id}>{i.nombre} ({simboloUnidad(i.unidad)})</option>
                              ))}
                            </optgroup>
                          ))}
                        </Select>
                      </FormField>
                      <FormField label={`Cantidad por plato${insumoActual ? ` (${simboloUnidad(insumoActual.unidad)})` : ""}`}>
                        <Input className="min-h-12 text-base" value={nuevo.cantidad} onChange={(e) => setNuevo((p) => ({ ...p, cantidad: e.target.value }))} type="number" inputMode="decimal" min="0.001" step="0.001" />
                      </FormField>
                      <Button type="button" variant="outline" className="min-h-12 border-2" onClick={agregar}>
                        <Plus className="h-5 w-5" aria-hidden="true" /> Añadir
                      </Button>
                    </div>
                    {errorCampo && <p className="-mt-2 text-sm font-semibold text-brand-error" role="alert">{errorCampo}</p>}

                    <Button variant="orange" className="min-h-12 w-full text-base font-bold sm:w-auto" onClick={guardar} disabled={guardando}>
                      {guardando ? <Spinner size="sm" /> : "Guardar receta"}
                    </Button>
                  </>
                )}
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </section>
  );
}
