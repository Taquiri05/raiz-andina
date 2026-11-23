import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Pencil, Eye, EyeOff, Ban, CircleCheck, UtensilsCrossed, Sparkles } from "lucide-react";
import { ETIQUETAS_PRODUCTO, ORDEN_ETIQUETAS } from "@/components/carta/etiquetas";
import { ImagenProducto } from "@/components/ui/ImagenProducto";
import { categoriaService } from "@/services/categoriaService";
import { cartaService } from "@/services/cartaService";
import { getErrorMessage } from "@/services/api";
import { productoSchema, validarImagenProducto } from "@/schemas/productoSchema";
import { formatearPrecio } from "@/utils/formatters";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Input, Textarea } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { FormField } from "@/components/ui/Label";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent } from "@/components/ui/Card";
import { LoadingPage, Alert, Spinner } from "@/components/ui/Spinner";
import { PanelTitulo } from "@/components/admin/PanelTitulo";

/**
 * /admin/sede/productos — CRUD de productos de la sede administrada
 * (RF-MEN-03/04/05). Usa tarjetas y modales con datos de la sede real,
 * disponibilidad calculada por el backend y subida de imagen a Cloudinary
 * en dos pasos (crear/editar el producto y, solo si se eligió un archivo,
 * subir la imagen aparte).
 */
export default function AdminSedeProductosPage() {
  const { sedeId } = useOutletContext();

  const [productos, setProductos] = useState([]);
  const [categorias, setCategorias] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editando, setEditando] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [archivoImagen, setArchivoImagen] = useState(null);
  const [errorImagen, setErrorImagen] = useState("");
  const [accionesEnVuelo, setAccionesEnVuelo] = useState(new Set());
  const [etiquetasEditadas, setEtiquetasEditadas] = useState([]);
  const [recomendadoId, setRecomendadoId] = useState(null);

  const form = useForm({ resolver: zodResolver(productoSchema) });

  const cargar = async () => {
    setLoading(true);
    setError("");
    try {
      const [cats, activos, inactivos] = await Promise.all([
        categoriaService.listar(sedeId),
        cartaService.getPlatillos({ sede_id: sedeId, activo: true }),
        cartaService.getPlatillos({ sede_id: sedeId, activo: false }),
      ]);
      setCategorias(cats);
      cartaService
        .getRecomendadoDelDia(sedeId)
        .then((r) => setRecomendadoId(r.platillo?.id ?? null))
        .catch(() => setRecomendadoId(null));
      setProductos(
        [...activos, ...inactivos].sort(
          (a, b) => a.categoria.localeCompare(b.categoria) || a.nombre.localeCompare(b.nombre)
        )
      );
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (sedeId) cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sedeId]);

  const abrirCrear = () => {
    setEditando(null);
    setArchivoImagen(null);
    setErrorImagen("");
    form.reset({ nombre: "", descripcion: "", precio: "", categoria_id: categorias[0]?.id });
    setEtiquetasEditadas([]);
    setModalOpen(true);
  };

  const abrirEditar = (producto) => {
    setEditando(producto);
    setArchivoImagen(null);
    setErrorImagen("");
    form.reset({
      nombre: producto.nombre,
      descripcion: producto.descripcion || "",
      precio: producto.precio,
      categoria_id: producto.categoria_id,
    });
    setEtiquetasEditadas(producto.etiquetas || []);
    setModalOpen(true);
  };

  const onCambiarArchivo = (e) => {
    const archivo = e.target.files?.[0];
    if (!archivo) {
      setArchivoImagen(null);
      setErrorImagen("");
      return;
    }
    const mensaje = validarImagenProducto(archivo);
    if (mensaje) {
      setErrorImagen(mensaje);
      setArchivoImagen(null);
      e.target.value = "";
      return;
    }
    setErrorImagen("");
    setArchivoImagen(archivo);
  };

  const onSubmit = async (datos) => {
    setSubmitting(true);
    try {
      let producto;
      if (editando) {
        producto = await cartaService.actualizarPlatillo(editando.id, datos);
      } else {
        producto = await cartaService.crearPlatillo({ ...datos, sede_id: sedeId });
      }
      if (archivoImagen) {
        producto = await cartaService.subirImagenPlatillo(producto.id, archivoImagen);
      }
      const antes = editando?.etiquetas || [];
      if (etiquetasEditadas.length !== antes.length || etiquetasEditadas.some((e) => !antes.includes(e))) {
        await cartaService.asignarEtiquetas(producto.id, etiquetasEditadas);
      }
      setModalOpen(false);
      await cargar();
    } catch (err) {
      if (err.response?.data?.campo === "nombre") {
        form.setError("nombre", { message: err.response.data.error });
      } else {
        setError(getErrorMessage(err));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const conAccionEnVuelo = async (id, accion) => {
    setAccionesEnVuelo((prev) => new Set(prev).add(id));
    try {
      await accion();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setAccionesEnVuelo((prev) => {
        const copia = new Set(prev);
        copia.delete(id);
        return copia;
      });
    }
  };

  const toggleActivo = (producto) =>
    conAccionEnVuelo(producto.id, async () => {
      await cartaService.cambiarEstadoPlatillo(producto.id, !producto.activo);
      setProductos((prev) =>
        prev.map((p) => (p.id === producto.id ? { ...p, activo: !producto.activo } : p))
      );
    });

  const toggleAgotado = (producto) =>
    conAccionEnVuelo(producto.id, async () => {
      const actualizado = await cartaService.marcarAgotado(producto.id, !producto.agotado_manual);
      setProductos((prev) => prev.map((p) => (p.id === producto.id ? actualizado : p)));
    });

  const alternarEtiqueta = (etiqueta) =>
    setEtiquetasEditadas((prev) =>
      prev.includes(etiqueta) ? prev.filter((e) => e !== etiqueta) : ORDEN_ETIQUETAS.filter((e) => e === etiqueta || prev.includes(e))
    );

  const alternarRecomendado = (producto) =>
    conAccionEnVuelo(producto.id, async () => {
      if (recomendadoId === producto.id) {
        await cartaService.quitarRecomendado(sedeId);
        setRecomendadoId(null);
      } else {
        await cartaService.elegirRecomendado(producto.id, sedeId);
        setRecomendadoId(producto.id);
      }
    });

  if (loading) return <LoadingPage message="Cargando productos..." />;

  return (
    <div>
      <PanelTitulo className="mb-6" titulo="Productos de la sede" acciones={<Button variant="orange" onClick={abrirCrear} disabled={categorias.length === 0}>
          <Plus className="h-4 w-4" />
          Nuevo producto
        </Button>}>Platos y bebidas de tu carta: precio, disponibilidad y etiquetas.</PanelTitulo>

      {error && <Alert variant="error" className="mb-4">{error}</Alert>}

      {productos.length === 0 ? (
        <p className="text-center text-brand-muted py-12">
          Esta sede todavía no tiene productos. Crea el primero.
        </p>
      ) : (
        <div className="grid gap-3">
          {productos.map((p) => {
            const enVuelo = accionesEnVuelo.has(p.id);
            return (
              <Card key={p.id} data-producto={p.nombre} data-disponible={p.disponible}>
                <CardContent className="flex flex-wrap items-center gap-4 pt-6 sm:flex-nowrap">
                  <ImagenProducto
                    url={p.imagen_url}
                    alt={p.nombre}
                    ancho={128}
                    proporcion="1/1"
                    className="h-16 w-16 shrink-0 rounded-lg"
                    fallback={
                      <div className="flex h-full w-full items-center justify-center">
                        <UtensilsCrossed className="h-6 w-6 text-brand-orange/40" />
                      </div>
                    }
                  />

                  <div className="min-w-0 flex-1 basis-[12rem]">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="truncate font-display text-xl font-extrabold text-brand-ink">{p.nombre}</h3>
                      <Badge variant={p.activo ? "success" : "danger"}>
                        {p.activo ? "Activo" : "Inactivo"}
                      </Badge>
                      {recomendadoId === p.id && <Badge variant="info" data-recomendado-hoy>Recomendado hoy</Badge>}
                      {(p.etiquetas || []).map((e) => (
                        e === "MAS_VENDIDO" ? (
                          <Badge key={e} variant={ETIQUETAS_PRODUCTO[e].variant} data-etiqueta-calculada aria-label="Más vendido. Calculada automáticamente">
                            Más vendido · Calculada automáticamente
                          </Badge>
                        ) : <Badge key={e} variant={ETIQUETAS_PRODUCTO[e]?.variant}>{ETIQUETAS_PRODUCTO[e]?.label || e}</Badge>
                      ))}
                      {p.agotado_manual && <Badge variant="warning">Agotado (manual)</Badge>}
                      {!p.agotado_manual && p.agotado_auto && (
                        <Badge variant="warning">Agotado (auto)</Badge>
                      )}
                    </div>
                    <p className="mt-1 text-base text-brand-muted">
                      <span className="font-display text-xl font-extrabold tabular-nums text-brand-orange">{formatearPrecio(p.precio)}</span> · {p.categoria}
                    </p>
                  </div>

                  <div className="flex w-full shrink-0 flex-wrap gap-2 pt-1 sm:w-auto sm:justify-end">
                    <Button variant="outline" size="sm" className="min-h-11" onClick={() => abrirEditar(p)} disabled={enVuelo} aria-label={`Editar ${p.nombre}`} title={`Editar ${p.nombre}`}>
                      <Pencil className="h-4 w-4" />
                      Editar
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => alternarRecomendado(p)}
                      disabled={enVuelo || (!p.activo && recomendadoId !== p.id)}
                      aria-pressed={recomendadoId === p.id}
                      aria-label={recomendadoId === p.id ? `Quitar ${p.nombre} como destacado de hoy` : `Destacar ${p.nombre} hoy`}
                      title={recomendadoId === p.id ? "Quitar destacado de hoy" : "Destacar hoy"}
                      data-recomendar
                      className="min-h-11"
                    >
                      <Sparkles className={`h-4 w-4 ${recomendadoId === p.id ? "text-brand-orange" : ""}`} />
                      {recomendadoId === p.id ? "Quitar destacado" : "Destacar"}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => toggleAgotado(p)}
                      disabled={enVuelo}
                      aria-label={p.agotado_manual ? `Marcar disponible: ${p.nombre}` : `Marcar agotado: ${p.nombre}`}
                      title={p.agotado_manual ? "Marcar disponible" : "Marcar agotado"}
                      className="min-h-11"
                    >
                      {p.agotado_manual ? <CircleCheck className="h-4 w-4" /> : <Ban className="h-4 w-4" />}
                      {p.agotado_manual ? "Marcar disponible" : "Marcar agotado"}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => toggleActivo(p)}
                      disabled={enVuelo}
                      aria-label={p.activo ? `Ocultar ${p.nombre}` : `Mostrar ${p.nombre}`}
                      title={p.activo ? "Ocultar" : "Mostrar"}
                      className="min-h-11"
                    >
                      {p.activo ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      {p.activo ? "Ocultar" : "Mostrar"}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editando ? "Editar producto" : "Nuevo producto"}
      >
        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
          <FormField label="Nombre" required error={form.formState.errors.nombre?.message}>
            <Input {...form.register("nombre")} />
          </FormField>
          <FormField label="Descripción" error={form.formState.errors.descripcion?.message}>
            <Textarea {...form.register("descripcion")} />
          </FormField>
          <FormField label="Precio (S/)" required error={form.formState.errors.precio?.message}>
            <Input type="number" step="0.01" min="0.01" {...form.register("precio")} />
          </FormField>
          <FormField label="Categoría" required error={form.formState.errors.categoria_id?.message}>
            <Select {...form.register("categoria_id")}>
              {categorias.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}{c.activo ? "" : " (oculta)"}
                </option>
              ))}
            </Select>
          </FormField>
          <fieldset aria-describedby="ayuda-etiqueta-mas-vendido">
            <legend className="text-sm font-medium text-brand-ink mb-1">Etiquetas</legend>
            <div className="flex flex-wrap gap-4">
              {ORDEN_ETIQUETAS.map((e) => (
                <label key={e} className="flex items-center gap-2 text-sm text-brand-ink">
                  <input
                    type="checkbox"
                    checked={etiquetasEditadas.includes(e)}
                    onChange={() => alternarEtiqueta(e)}
                    data-etiqueta-opcion={e}
                  />
                  {ETIQUETAS_PRODUCTO[e].label}
                </label>
              ))}
            </div>
            <p id="ayuda-etiqueta-mas-vendido" className="mt-2 text-sm text-brand-muted">
              Más vendido se calcula automáticamente con las ventas confirmadas de los últimos 30 días.
            </p>
          </fieldset>
          <FormField label="Imagen (JPG, PNG o WebP, máx. 5MB)" error={errorImagen}>
            <Input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={onCambiarArchivo}
            />
          </FormField>
          {editando?.imagen_url && !archivoImagen && (
            <p className="text-sm text-brand-muted -mt-2">
              Ya tiene una imagen - elige un archivo para reemplazarla.
            </p>
          )}
          <Button type="submit" variant="orange" className="w-full" disabled={submitting}>
            {submitting ? <Spinner size="sm" /> : editando ? "Guardar cambios" : "Crear producto"}
          </Button>
        </form>
      </Modal>
    </div>
  );
}
