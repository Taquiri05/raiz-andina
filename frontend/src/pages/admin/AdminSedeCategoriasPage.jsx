import { useCallback, useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { ArrowDown, ArrowUp, Eye, EyeOff, Pencil, Plus, Trash2 } from "lucide-react";
import { categoriaService } from "@/services/categoriaService";
import { getErrorMessage } from "@/services/api";
import { Modal } from "@/components/admin/AdminCards";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { PanelTitulo } from "@/components/admin/PanelTitulo";

/**
 * /admin/sede/categorias — Categorías de la carta de la sede: crear, renombrar, ordenar (subir/bajar), ocultar y
 * eliminar. Una categoría con productos solo se elimina moviéndolos a otra categoría de la misma sede.
 */
export default function AdminSedeCategoriasPage() {
  const { sedeId } = useOutletContext();
  const [categorias, setCategorias] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState("");
  const [exito, setExito] = useState("");
  const [nueva, setNueva] = useState("");
  const [editando, setEditando] = useState(null); // { id, nombre }
  const [aEliminar, setAEliminar] = useState(null);
  const [destino, setDestino] = useState("");

  const cargar = useCallback(async () => {
    if (!sedeId) return;
    setCargando(true);
    setError("");
    try {
      setCategorias(await categoriaService.listar(sedeId));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, [sedeId]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  const ejecutar = async (accion, mensajeExito) => {
    setOcupado(true);
    setError("");
    setExito("");
    try {
      await accion();
      if (mensajeExito) setExito(mensajeExito);
      return true;
    } catch (err) {
      setError(getErrorMessage(err));
      return false;
    } finally {
      setOcupado(false);
    }
  };

  const crear = async (e) => {
    e.preventDefault();
    if (!nueva.trim()) return;
    const ok = await ejecutar(async () => {
      await categoriaService.crear(sedeId, { nombre: nueva.trim() });
      setCategorias(await categoriaService.listar(sedeId));
    }, `Categoría «${nueva.trim()}» creada. Ya puedes asignarle platos.`);
    if (ok) setNueva("");
  };

  const guardarNombre = async (e) => {
    e.preventDefault();
    if (!editando) return;
    const ok = await ejecutar(async () => {
      await categoriaService.actualizar(editando.id, { nombre: editando.nombre });
      setCategorias(await categoriaService.listar(sedeId));
    }, "Nombre actualizado.");
    if (ok) setEditando(null);
  };

  const alternarVisible = (categoria) =>
    ejecutar(
      async () => {
        await categoriaService.actualizar(categoria.id, { activo: !categoria.activo });
        setCategorias(await categoriaService.listar(sedeId));
      },
      categoria.activo ? `«${categoria.nombre}» oculta: ya no se muestra en la carta.` : `«${categoria.nombre}» visible en la carta.`
    );

  const mover = (indice, delta) => {
    const ids = categorias.map((c) => c.id);
    const [id] = ids.splice(indice, 1);
    ids.splice(indice + delta, 0, id);
    return ejecutar(async () => setCategorias(await categoriaService.ordenar(sedeId, ids)), "Orden actualizado.");
  };

  const abrirEliminar = (categoria) => {
    setAEliminar(categoria);
    setDestino("");
    setError("");
    setExito("");
  };

  const confirmarEliminar = async () => {
    const ok = await ejecutar(async () => {
      await categoriaService.eliminar(aEliminar.id, destino ? Number(destino) : undefined);
      setCategorias(await categoriaService.listar(sedeId));
    }, `Categoría «${aEliminar.nombre}» eliminada.`);
    if (ok) setAEliminar(null);
  };

  if (!sedeId) return <EmptyState title="Elige una sede" description="Selecciona la sede que quieres administrar." />;
  if (cargando) return <LoadingPage message="Cargando las categorías..." />;

  const otras = aEliminar ? categorias.filter((c) => c.id !== aEliminar.id) : [];
  const tieneProductos = (aEliminar?.total_productos ?? 0) > 0;

  return (
    <div className="w-full min-w-0 space-y-5" data-pantalla="categorias-sede">
      <PanelTitulo titulo="Categorías de la carta">Son las secciones que ven tus clientes (Pollo, Carnes, Cocteles…). Ordénalas con las flechas, ocúltalas sin borrar sus platos o elimínalas moviendo sus platos a otra categoría.</PanelTitulo>

      {error && <Alert variant="error">{error}</Alert>}
      {exito && <Alert variant="success">{exito}</Alert>}

      <Card>
        <CardContent className="p-4 sm:p-5">
          <form onSubmit={crear} className="flex flex-col gap-3 sm:flex-row sm:items-end" data-form-nueva-categoria>
            <div className="min-w-0 flex-1">
              <label htmlFor="nueva-categoria" className="mb-1.5 block text-sm font-semibold text-brand-ink">
                Nueva categoría
              </label>
              <Input id="nueva-categoria" value={nueva} onChange={(e) => setNueva(e.target.value)} maxLength={100} placeholder="Ej.: Platos marinos" autoComplete="off" />
            </div>
            <Button type="submit" variant="orange" disabled={ocupado || !nueva.trim()} className="w-full sm:w-auto">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Crear categoría
            </Button>
          </form>
        </CardContent>
      </Card>

      {categorias.length === 0 ? (
        <EmptyState title="Todavía no tienes categorías" description="Crea la primera para empezar a ordenar tu carta." />
      ) : (
        <ul className="space-y-3" aria-label="Categorías de la sede">
          {categorias.map((categoria, indice) => (
            <li key={categoria.id}>
              <Card data-categoria={categoria.nombre} data-oculta={categoria.activo ? "false" : "true"} className={categoria.activo ? "" : "border-dashed bg-brand-cream/40"}>
                <CardContent className="space-y-3 p-4">
                  {editando?.id === categoria.id ? (
                    <form onSubmit={guardarNombre} className="flex flex-col gap-2 sm:flex-row">
                      <label htmlFor={`renombrar-${categoria.id}`} className="sr-only">
                        Nuevo nombre de {categoria.nombre}
                      </label>
                      <Input id={`renombrar-${categoria.id}`} value={editando.nombre} onChange={(e) => setEditando({ id: categoria.id, nombre: e.target.value })} maxLength={100} autoFocus />
                      <div className="flex gap-2">
                        <Button type="submit" variant="orange" disabled={ocupado || !editando.nombre.trim()}>
                          Guardar
                        </Button>
                        <Button type="button" variant="ghost" onClick={() => setEditando(null)}>
                          Cancelar
                        </Button>
                      </div>
                    </form>
                  ) : (
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <span className="font-display text-lg font-bold text-brand-brick">{categoria.nombre}</span>
                      <Badge variant={categoria.activo ? "success" : "info"}>{categoria.activo ? "Visible" : "Oculta"}</Badge>
                      <span className="text-sm text-brand-muted">
                        {categoria.total_productos === 1 ? "1 plato" : `${categoria.total_productos} platos`}
                      </span>
                    </div>
                  )}

                  <div className="flex flex-wrap gap-2">
                    <Button variant="outline" size="sm" disabled={ocupado || indice === 0} onClick={() => mover(indice, -1)} aria-label={`Subir ${categoria.nombre}`}>
                      <ArrowUp className="h-4 w-4" aria-hidden="true" />
                      Subir
                    </Button>
                    <Button variant="outline" size="sm" disabled={ocupado || indice === categorias.length - 1} onClick={() => mover(indice, 1)} aria-label={`Bajar ${categoria.nombre}`}>
                      <ArrowDown className="h-4 w-4" aria-hidden="true" />
                      Bajar
                    </Button>
                    <Button variant="outline" size="sm" disabled={ocupado} onClick={() => setEditando({ id: categoria.id, nombre: categoria.nombre })} aria-label={`Renombrar ${categoria.nombre}`}>
                      <Pencil className="h-4 w-4" aria-hidden="true" />
                      Renombrar
                    </Button>
                    <Button variant="outline" size="sm" disabled={ocupado} onClick={() => alternarVisible(categoria)} aria-label={`${categoria.activo ? "Ocultar" : "Mostrar"} ${categoria.nombre}`}>
                      {categoria.activo ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
                      {categoria.activo ? "Ocultar" : "Mostrar"}
                    </Button>
                    <Button variant="outline" size="sm" disabled={ocupado} onClick={() => abrirEliminar(categoria)} aria-label={`Eliminar ${categoria.nombre}`} className="text-brand-error hover:border-brand-error hover:text-brand-error">
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                      Eliminar
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}

      <Modal open={Boolean(aEliminar)} onClose={() => setAEliminar(null)} title={aEliminar ? `Eliminar «${aEliminar.nombre}»` : "Eliminar"}>
        {aEliminar && (
          <div className="space-y-4">
            {tieneProductos ? (
              <>
                <p className="text-brand-ink">
                  Esta categoría tiene <strong>{aEliminar.total_productos}</strong> {aEliminar.total_productos === 1 ? "plato" : "platos"}. Elige a qué categoría pasarlos antes de eliminarla.
                </p>
                <div>
                  <label htmlFor="destino-categoria" className="mb-1.5 block text-sm font-semibold text-brand-ink">
                    Mover los platos a
                  </label>
                  <Select id="destino-categoria" value={destino} onChange={(e) => setDestino(e.target.value)}>
                    <option value="">Elige una categoría…</option>
                    {otras.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.nombre}
                        {c.activo ? "" : " (oculta)"}
                      </option>
                    ))}
                  </Select>
                  {otras.length === 0 && <p className="mt-2 text-sm text-brand-error">Crea otra categoría primero para poder mover los platos.</p>}
                </div>
              </>
            ) : (
              <p className="text-brand-ink">Se eliminará la categoría. Esta acción no se puede deshacer.</p>
            )}
            <div className="flex flex-wrap justify-end gap-2">
              <Button variant="ghost" onClick={() => setAEliminar(null)} disabled={ocupado}>
                Cancelar
              </Button>
              <Button variant="destructive" onClick={confirmarEliminar} disabled={ocupado || (tieneProductos && !destino)} data-confirmar-eliminar-categoria>
                {tieneProductos ? "Mover y eliminar" : "Eliminar"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
