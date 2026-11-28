import { useCallback, useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { ArrowDown, ArrowUp, Eye, EyeOff, Layers, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { categoriaService } from "@/services/categoriaService";
import { getErrorMessage } from "@/services/api";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { PanelTitulo } from "@/components/admin/PanelTitulo";
import { normalizarTexto } from "@/utils/busqueda";
import "./sede-categorias.css";

/**
 * /admin/sede/categorias — Categorías de la carta de la sede: crear, renombrar, ordenar (subir/bajar), ocultar y
 * eliminar. Una categoría con productos solo se elimina moviéndolos a otra categoría de la misma sede.
 */
export default function AdminSedeCategoriasPage() {
  const { sedeId } = useOutletContext();
  if (!sedeId) return <EmptyState title="Elige una sede" description="Selecciona la sede que quieres administrar." />;
  return <CategoriasSede key={sedeId} sedeId={sedeId} />;
}

function CategoriasSede({ sedeId }) {
  const [categorias, setCategorias] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState("");
  const [exito, setExito] = useState("");
  const [nueva, setNueva] = useState("");
  const [editando, setEditando] = useState(null); // { id, nombre }
  const [aEliminar, setAEliminar] = useState(null);
  const [destino, setDestino] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [filtro, setFiltro] = useState("todas");

  const cargar = useCallback(async () => {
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
    if (ok) {
      setNueva("");
      setBusqueda("");
      setFiltro("todas");
    }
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

  if (cargando) return <LoadingPage message="Cargando las categorías..." />;

  const otras = aEliminar ? categorias.filter((c) => c.id !== aEliminar.id) : [];
  const tieneProductos = (aEliminar?.total_productos ?? 0) > 0;
  const totalVisibles = categorias.filter((c) => c.activo).length;
  const resumen = [
    { id: "todas", etiqueta: "Total categorías", filtro: "Todas", total: categorias.length, Icono: Layers },
    { id: "visibles", etiqueta: "Visibles", filtro: "Visibles", total: totalVisibles, Icono: Eye },
    { id: "ocultas", etiqueta: "Ocultas", filtro: "Ocultas", total: categorias.length - totalVisibles, Icono: EyeOff },
  ];
  const consulta = normalizarTexto(busqueda);
  const resultados = categorias.map((categoria, indice) => ({ categoria, indice })).filter(({ categoria }) =>
    (filtro === "todas" || (filtro === "visibles") === Boolean(categoria.activo)) &&
    normalizarTexto(categoria.nombre).includes(consulta)
  );

  return (
    <div className="sede-categorias" data-pantalla="categorias-sede">
      <PanelTitulo titulo="Categorías de la carta" className="sede-categorias-titulo">
        Organiza el orden y la visibilidad de las secciones de tu carta.
      </PanelTitulo>

      {error && !aEliminar && <Alert variant="error">{error}</Alert>}
      {exito && <Alert variant="success">{exito}</Alert>}

      <ul className="sede-categorias-resumen" aria-label="Resumen de categorías">
        {resumen.map(({ id, etiqueta, total, Icono }) => (
          <li key={id} data-filtro={id}>
            <span className="sede-categorias-icono"><Icono aria-hidden="true" /></span>
            <div><span>{etiqueta}</span><strong>{total}</strong></div>
          </li>
        ))}
      </ul>

      <div className="sede-categorias-herramientas">
        <div className="sede-categorias-filtros">
          <label className="sede-productos-busqueda">
            <Search aria-hidden="true" />
            <span className="sr-only">Buscar categoría</span>
            <input type="search" placeholder="Buscar categoría…" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
          </label>
          <div className="sede-categorias-estados" role="group" aria-label="Filtrar por visibilidad">
            {resumen.map(({ id, filtro: etiqueta, total }) => (
              <button key={id} type="button" aria-pressed={filtro === id} onClick={() => setFiltro(id)}>
                {etiqueta} <span>({total})</span>
              </button>
            ))}
          </div>
        </div>
        <form onSubmit={crear} className="sede-categorias-crear" data-form-nueva-categoria>
          <label className="sr-only" htmlFor="nueva-categoria">Nueva categoría</label>
          <Input id="nueva-categoria" value={nueva} onChange={(e) => setNueva(e.target.value)} maxLength={100} placeholder="Nueva categoría" autoComplete="off" />
          <Button type="submit" variant="orange" disabled={ocupado || !nueva.trim()}>
            <Plus aria-hidden="true" /> Crear categoría
          </Button>
        </form>
      </div>

      {categorias.length === 0 ? (
        <div className="sede-categorias-vacio">
          <EmptyState icon={Layers} title="Todavía no tienes categorías" description="Crea la primera para empezar a ordenar tu carta." />
        </div>
      ) : resultados.length === 0 ? (
        <div className="sede-categorias-vacio">
          <EmptyState icon={Search} title="No hay categorías con estos filtros" action={(
            <Button variant="outline" onClick={() => { setBusqueda(""); setFiltro("todas"); }}>Limpiar filtros</Button>
          )} />
        </div>
      ) : (
        <ol className="sede-categorias-lista" aria-label="Categorías de la sede">
          {resultados.map(({ categoria, indice }) => (
            <li key={categoria.id} value={indice + 1} className="sede-categoria-fila" data-categoria={categoria.nombre} data-oculta={!categoria.activo}>
              <span className="sede-categoria-posicion" aria-hidden="true">{indice + 1}</span>
              {editando?.id === categoria.id ? (
                <form onSubmit={guardarNombre} className="sede-categoria-renombrar">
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
                <>
                  <div className="sede-categoria-identidad">
                    <h3>{categoria.nombre}</h3>
                    <span className="sede-categoria-estado">
                      {categoria.activo ? <Eye aria-hidden="true" /> : <EyeOff aria-hidden="true" />}
                      {categoria.activo ? "Visible" : "Oculta"}
                    </span>
                    <span className="sede-categoria-productos">
                      {categoria.total_productos === 1 ? "1 plato" : `${categoria.total_productos} platos`}
                    </span>
                  </div>

                  <div className="sede-categoria-acciones">
                      <Button variant="outline" size="sm" disabled={ocupado || indice === 0} onClick={() => mover(indice, -1)} aria-label={`Subir ${categoria.nombre}`}>
                        <ArrowUp className="h-4 w-4" aria-hidden="true" />
                      </Button>
                      <Button variant="outline" size="sm" disabled={ocupado || indice === categorias.length - 1} onClick={() => mover(indice, 1)} aria-label={`Bajar ${categoria.nombre}`}>
                        <ArrowDown className="h-4 w-4" aria-hidden="true" />
                      </Button>
                      <Button variant="orange" size="sm" disabled={ocupado} onClick={() => setEditando({ id: categoria.id, nombre: categoria.nombre })} aria-label={`Renombrar ${categoria.nombre}`}>
                        <Pencil className="h-4 w-4" aria-hidden="true" />
                        Renombrar
                      </Button>
                      <Button variant="outline" size="sm" disabled={ocupado} onClick={() => alternarVisible(categoria)} aria-label={`${categoria.activo ? "Ocultar" : "Mostrar"} ${categoria.nombre}`}>
                        {categoria.activo ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
                        {categoria.activo ? "Ocultar" : "Mostrar"}
                      </Button>
                      <Button variant="outline" size="sm" disabled={ocupado} onClick={() => abrirEliminar(categoria)} aria-label={`Eliminar ${categoria.nombre}`} className="sede-categoria-eliminar">
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                        Eliminar
                      </Button>
                  </div>
                </>
              )}
            </li>
          ))}
        </ol>
      )}

      <Modal open={Boolean(aEliminar)} onClose={() => { if (!ocupado) setAEliminar(null); }} title={aEliminar ? `Eliminar «${aEliminar.nombre}»` : "Eliminar"}>
        {aEliminar && (
          <div className="space-y-4">
            {error && <Alert variant="error">{error}</Alert>}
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
