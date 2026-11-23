import { ImagenProducto } from "@/components/ui/ImagenProducto";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  Bike,
  Check,
  Minus,
  Plus,
  ShoppingCart,
  Store,
  Trash2,
  UtensilsCrossed,
} from "lucide-react";
import { construirCheckoutSchema } from "@/schemas/checkoutSchema";
import { pedidoService } from "@/services/pedidoService";
import { guardarTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { useSedeStore } from "@/store/sedeStore";
import { useCarritoStore } from "@/store/carritoStore";
import { formatearPrecio } from "@/utils/formatters";
import { hayAviso } from "@/utils/repetirPedido";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input, Textarea } from "@/components/ui/Input";
import { InputCelular } from "@/components/ui/InputCelular";
import { FormField } from "@/components/ui/Label";
import { Alert, Spinner } from "@/components/ui/Spinner";
import { CuponCheckout } from "@/components/fidelizacion/CuponCheckout";
import { BotonUbicacion } from "@/components/pedido/BotonUbicacion";
import { cn } from "@/lib/utils";

// Mismo estilo notorio que los filtros de la carta: borde terracota, más alto y letra grande.
const campo = (error) =>
  cn(
    "min-h-14 rounded-xl border-2 bg-brand-surface px-4 text-base font-semibold shadow-card transition duration-150 placeholder:font-medium placeholder:text-brand-ink/75",
    error
      ? "border-brand-error focus:border-brand-error focus:ring-brand-error"
      : "border-brand-accent hover:border-brand-brick focus:border-brand-brick focus:ring-4 focus:ring-brand-gold focus:ring-offset-0"
  );

const TITULO_SECCION = "font-display text-xl font-extrabold text-brand-ink sm:text-2xl";

/** Fila compacta del resumen: cantidad editable, quitar y nota opcional. */
function ItemCarrito({ item, onActualizarCantidad, onActualizarNota, onQuitar }) {
  const notaId = "nota-" + item.productoId;
  const [notaAbierta, setNotaAbierta] = useState(Boolean(item.nota));

  return (
    <li className="flex gap-3 py-4 first:pt-0 last:pb-0">
      <ImagenProducto
        url={item.imagenUrl}
        alt={item.nombre}
        ancho={160}
        proporcion="1/1"
        className="h-16 w-16 shrink-0 rounded-lg"
        fallback={
          <div className="flex h-full w-full items-center justify-center">
            <UtensilsCrossed className="h-6 w-6 text-brand-orange/40" strokeWidth={1.5} />
          </div>
        }
      />

      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="break-words font-display text-base font-extrabold leading-tight text-brand-ink">{item.nombre}</p>
            <p className="mt-0.5 text-sm font-semibold text-brand-muted">{formatearPrecio(item.precio)} c/u</p>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="-mr-2 -mt-1 h-11 w-11 shrink-0 text-brand-error"
            onClick={() => onQuitar(item.productoId)}
            aria-label={"Quitar " + item.nombre}
          >
            <Trash2 className="h-5 w-5" />
          </Button>
        </div>

        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center rounded-xl border-2 border-brand-accent bg-brand-surface">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="h-11 w-11"
              onClick={() => onActualizarCantidad(item.productoId, item.cantidad - 1)}
              aria-label="Quitar una unidad"
            >
              <Minus className="h-4 w-4" />
            </Button>
            <span className="w-8 text-center text-base font-bold tabular-nums text-brand-ink" aria-live="polite">
              {item.cantidad}
            </span>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="h-11 w-11"
              onClick={() => onActualizarCantidad(item.productoId, item.cantidad + 1)}
              aria-label="Agregar una unidad"
            >
              <Plus className="h-4 w-4" />
            </Button>
          </div>
          <span className="text-base font-bold tabular-nums text-brand-ink">{formatearPrecio(item.precio * item.cantidad)}</span>
        </div>

        {notaAbierta ? (
          <div>
            <label htmlFor={notaId} className="sr-only">
              Nota para {item.nombre}
            </label>
            <Textarea
              id={notaId}
              value={item.nota}
              onChange={(e) => onActualizarNota(item.productoId, e.target.value)}
              placeholder="Nota para este platillo (ej. sin ají)"
              className="h-20 min-h-0 rounded-xl border-2 border-brand-accent text-base"
              maxLength={150}
            />
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setNotaAbierta(true)}
            className="min-h-11 rounded text-base font-bold text-brand-brick underline underline-offset-4 hover:text-brand-orange focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange"
          >
            Agregar nota
          </button>
        )}
      </div>
    </li>
  );
}

function OpcionModalidad({ valor, actual, icono: Icono, titulo, descripcion, registro }) {
  const elegida = actual === valor;
  return (
    <label
      className={cn(
        "relative flex cursor-pointer items-start gap-3 rounded-xl border-2 p-4 transition-colors duration-150 focus-within:ring-4 focus-within:ring-brand-gold",
        elegida ? "border-brand-brick bg-brand-gold/20 shadow-card" : "border-brand-line bg-brand-surface hover:border-brand-accent"
      )}
    >
      <input type="radio" value={valor} className="sr-only" {...registro} />
      <span className={cn("flex h-11 w-11 shrink-0 items-center justify-center rounded-full", elegida ? "bg-brand-brick text-brand-surface" : "bg-brand-cream text-brand-brick")}>
        <Icono className="h-6 w-6" aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-base font-bold text-brand-ink">{titulo}</span>
        <span className="mt-0.5 block text-sm font-medium text-brand-muted">{descripcion}</span>
      </span>
      {elegida && <Check className="h-5 w-5 shrink-0 text-brand-brick" aria-hidden="true" />}
    </label>
  );
}

function AvisoRepetir({ aviso }) {
  if (!hayAviso(aviso)) return null;
  return (
    <Alert variant="warning" className="mb-6" data-aviso-repetir>
      <p className="font-medium">Revisa tu pedido antes de confirmar.</p>
      {aviso.noDisponibles.length > 0 && (
        <div className="mt-2">
          <p>No pudimos agregar estos productos:</p>
          <ul className="list-disc pl-5">
            {aviso.noDisponibles.map((p) => (
              <li key={p.nombre}>{p.nombre}: {p.motivo}</li>
            ))}
          </ul>
        </div>
      )}
      {aviso.preciosCambiados.length > 0 && (
        <div className="mt-2">
          <p>Cambió el precio de:</p>
          <ul className="list-disc pl-5">
            {aviso.preciosCambiados.map((p) => (
              <li key={p.nombre}>{p.nombre}: {formatearPrecio(p.antes)} → {formatearPrecio(p.ahora)}</li>
            ))}
          </ul>
        </div>
      )}
    </Alert>
  );
}

function mensajeDisponibilidad(err, items) {
  const detalles = err.response?.data?.detalles;
  if (err.response?.status !== 422 || !Array.isArray(detalles)) return null;

  return detalles
    .map((detalle) => {
      const item = items.find((actual) => actual.productoId === detalle.producto_id);
      return item ? item.nombre + ": " + detalle.motivo : detalle.motivo;
    })
    .join(" ");
}

/**
 * Carrito y datos del pedido comparten una única pantalla para que el primer
 * pedido requiera cinco pantallas: sede, carta, pedido, confirmación y pago.
 * Escritorio: platos a la izquierda y tarjeta fija con entrega, datos, resumen y botón a la derecha.
 * El servidor sigue recalculando precio y disponibilidad al crear el pedido.
 */
export default function CarritoPage() {
  const navigate = useNavigate();
  const location = useLocation();
  // Aviso de "Repetir pedido": se lee una vez y se borra del historial para no repetirlo al recargar.
  const [avisoRepetir] = useState(() => location.state?.avisoRepetir || null);
  const { isAuthenticated, usuario } = useAuthStore();
  const esCliente = isAuthenticated && usuario?.rol === "CLIENTE";
  const [cupon, setCupon] = useState(null);
  const { sedeId } = useSedeStore();
  const {
    items,
    actualizarCantidad,
    actualizarNota,
    quitarItem,
    subtotal,
    itemsParaPedido,
    vaciarCarrito,
  } = useCarritoStore();
  const [error, setError] = useState("");
  const [sedeInactiva, setSedeInactiva] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const pedidoConfirmadoRef = useRef(false);
  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm({
    resolver: zodResolver(construirCheckoutSchema(isAuthenticated)),
    defaultValues: { modalidad: "RECOJO" },
  });
  const modalidad = watch("modalidad");

  useEffect(() => {
    if (location.state?.avisoRepetir) navigate(location.pathname, { replace: true, state: null });
  }, [location.pathname, location.state, navigate]);

  // Si cambia el carrito, el descuento calculado deja de ser válido: se vuelve a pedir.
  const subtotalActual = subtotal();
  useEffect(() => {
    setCupon(null);
  }, [subtotalActual]);

  useEffect(() => {
    if (!pedidoConfirmadoRef.current && items.length > 0 && !sedeId) {
      navigate("/elegir-sede", { replace: true });
    }
  }, [items.length, navigate, sedeId]);

  const onConfirmar = async (datos) => {
    setSubmitting(true);
    setError("");
    setSedeInactiva(false);

    try {
      const payload = {
        sede_id: sedeId,
        modalidad: datos.modalidad,
        items: itemsParaPedido(),
        ...(cupon ? { cupon_codigo: cupon.codigo } : {}),
        ...(datos.modalidad === "DELIVERY" ? { direccion_entrega: datos.direccion_entrega } : {}),
        ...(isAuthenticated
          ? {}
          : {
              invitado_nombre: datos.invitado_nombre,
              invitado_telefono: datos.invitado_telefono,
              invitado_email: datos.invitado_email,
            }),
      };
      const pedido = await pedidoService.crear(payload);

      if (pedido.token_seguimiento) {
        guardarTokenSeguimiento(pedido.codigo, pedido.token_seguimiento);
      }

      pedidoConfirmadoRef.current = true;
      vaciarCarrito();
      navigate("/pedido/confirmacion?codigo=" + encodeURIComponent(pedido.codigo), {
        replace: true,
        state: { id: pedido.id, codigo: pedido.codigo, total: pedido.total, modalidad: pedido.modalidad },
      });
    } catch (err) {
      if (err.response?.status === 409 && err.response.data?.codigo === "SEDE_INACTIVA") {
        // El carrito no se vacía: lo vacía sincronizarSede() si el cliente cambia de sede.
        setSedeInactiva(true);
      } else {
        setError(mensajeDisponibilidad(err, items) || getErrorMessage(err));
      }
    } finally {
      setSubmitting(false);
    }
  };

  if (items.length === 0) {
    return (
      <div className="page-container max-w-2xl mx-auto text-center py-20">
        <ShoppingCart className="h-12 w-12 text-brand-orange/50 mx-auto mb-4" strokeWidth={1.5} />
        <h1 className="font-display text-xl font-bold text-brand-brick mb-2">
          Tu carrito está vacío
        </h1>
        <p className="text-brand-muted mb-6">Agrega platillos desde la carta para armar tu pedido.</p>
        <Link to="/">
          <Button variant="orange">Ver la carta</Button>
        </Link>
      </div>
    );
  }

  if (!pedidoConfirmadoRef.current && !sedeId) return null;

  const totalConDescuento = subtotalActual - (cupon ? cupon.descuento : 0);
  const totalPlatillos = items.reduce((suma, item) => suma + item.cantidad, 0);

  return (
    <div className="page-container mx-auto max-w-6xl">
      <div className="mb-8 flex items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-extrabold text-brand-ink sm:text-4xl">Finalizar pedido</h1>
          <p className="mt-1 text-base font-medium text-brand-muted">Elige cómo recibirlo, completa tus datos y revisa tu pedido.</p>
        </div>
        <button
          type="button"
          onClick={vaciarCarrito}
          className="min-h-11 shrink-0 rounded px-2 text-base font-semibold text-brand-muted transition-colors hover:text-brand-error focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange"
        >
          Vaciar carrito
        </button>
      </div>

      <AvisoRepetir aviso={avisoRepetir} />

      {sedeInactiva && (
        <Alert variant="error" className="mb-6" data-sede-inactiva>
          <p>Esa sede ya no está disponible.</p>
          <Link
            to="/elegir-sede"
            className="mt-3 inline-flex min-h-11 items-center justify-center rounded-lg bg-brand-orange px-4 font-medium text-brand-surface transition hover:bg-brand-brick focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange"
          >
            Elegir otra sede
          </Link>
        </Alert>
      )}

      {error && (
        <Alert variant="error" className="mb-6">
          {error}
        </Alert>
      )}

      <form onSubmit={handleSubmit(onConfirmar)} className="grid min-w-0 grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_26rem] lg:items-start lg:gap-10">
        <div className="min-w-0 space-y-6">
          {/* Solo en móvil: el resumen queda al final del formulario, junto al botón; este enlace lleva a él. */}
          <a
            href="#tu-pedido"
            className="flex min-h-12 items-center justify-between gap-3 rounded-xl border-2 border-brand-line bg-brand-surface px-4 py-2 text-base font-bold text-brand-ink shadow-card focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold lg:hidden"
          >
            <span>
              {totalPlatillos} {totalPlatillos === 1 ? "platillo" : "platillos"} · {formatearPrecio(totalConDescuento)}
            </span>
            <span className="text-brand-brick underline underline-offset-4">Ver tu pedido</span>
          </a>

          <Card>
            <CardContent className="space-y-5 p-5 sm:p-6">
              <h2 className={TITULO_SECCION}>Modalidad de entrega</h2>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <OpcionModalidad
                  valor="RECOJO"
                  actual={modalidad}
                  icono={Store}
                  titulo="Recojo en sede"
                  descripcion="Pasas a recoger tu pedido cuando esté listo."
                  registro={register("modalidad")}
                />
                <OpcionModalidad
                  valor="DELIVERY"
                  actual={modalidad}
                  icono={Bike}
                  titulo="Delivery a domicilio"
                  descripcion="Te lo llevamos a la dirección que indiques."
                  registro={register("modalidad")}
                />
              </div>

              {modalidad === "DELIVERY" && (
                <div className="space-y-3">
                  <FormField label="Dirección de entrega" required error={errors.direccion_entrega?.message}>
                    <Input
                      placeholder="Av. Ejemplo 123, referencia"
                      autoComplete="street-address"
                      {...register("direccion_entrega")}
                      error={errors.direccion_entrega}
                      className={campo(errors.direccion_entrega)}
                    />
                  </FormField>
                  <BotonUbicacion
                    onDireccion={(direccion) => setValue("direccion_entrega", direccion, { shouldValidate: true, shouldDirty: true })}
                  />
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardContent className="space-y-5 p-5 sm:p-6">
              <h2 className={TITULO_SECCION}>Datos de contacto</h2>
              {isAuthenticated ? (
                <p className="text-base font-medium text-brand-muted">Usaremos los datos de tu cuenta para avisarte sobre tu pedido.</p>
              ) : (
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div className="sm:col-span-2">
                    <FormField label="Nombre completo" required error={errors.invitado_nombre?.message}>
                      <Input placeholder="Juan Pérez" autoComplete="name" {...register("invitado_nombre")} error={errors.invitado_nombre} className={campo(errors.invitado_nombre)} />
                    </FormField>
                  </div>
                  <FormField label="Teléfono" required error={errors.invitado_telefono?.message}>
                    <InputCelular {...register("invitado_telefono")} error={errors.invitado_telefono} className={campo(errors.invitado_telefono)} />
                  </FormField>
                  <FormField label="Correo electrónico" required error={errors.invitado_email?.message}>
                    <Input
                      type="email"
                      autoComplete="email"
                      placeholder="tucorreo@ejemplo.com"
                      {...register("invitado_email")}
                      error={errors.invitado_email}
                      className={campo(errors.invitado_email)}
                    />
                  </FormField>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        <aside id="tu-pedido" className="min-w-0 scroll-mt-24 lg:sticky lg:top-24 lg:max-h-[calc(100vh-7rem)] lg:overflow-y-auto lg:rounded-2xl">
          <Card className="border-2 border-brand-line shadow-elevated">
            <CardContent className="space-y-6 p-5 sm:p-6">
              <h2 className={TITULO_SECCION}>Tu pedido</h2>
              <ul className="divide-y divide-brand-line" aria-label="Platillos de tu pedido">
                {items.map((item) => (
                  <ItemCarrito
                    key={item.productoId}
                    item={item}
                    onActualizarCantidad={actualizarCantidad}
                    onActualizarNota={actualizarNota}
                    onQuitar={quitarItem}
                  />
                ))}
              </ul>

              {esCliente && (
                <CuponCheckout
                  subtotal={subtotalActual}
                  aplicado={cupon}
                  onAplicar={setCupon}
                  onQuitar={() => setCupon(null)}
                />
              )}

              <div className="space-y-3 border-t-2 border-brand-line pt-5">
                <h3 className="text-sm font-bold uppercase tracking-wider text-brand-muted">Resumen del pedido</h3>
                <dl className="space-y-2 text-base">
                  <div className="flex justify-between">
                    <dt className="font-medium text-brand-muted">Subtotal</dt>
                    <dd className="font-semibold tabular-nums">{formatearPrecio(subtotalActual)}</dd>
                  </div>
                  {cupon && (
                    <div className="flex justify-between text-brand-success" data-descuento-cupon>
                      <dt>Descuento ({cupon.codigo})</dt>
                      <dd className="font-semibold tabular-nums">−{formatearPrecio(cupon.descuento)}</dd>
                    </div>
                  )}
                  <div className="flex justify-between">
                    <dt className="font-medium text-brand-muted">Envío</dt>
                    <dd className="font-semibold">{modalidad === "DELIVERY" ? "Se calcula al confirmar" : "Sin costo"}</dd>
                  </div>
                  <div className="flex items-baseline justify-between border-t border-brand-line pt-3">
                    <dt className="font-display text-lg font-extrabold text-brand-ink">{modalidad === "DELIVERY" ? "Total sin envío" : "Total"}</dt>
                    <dd className="font-display text-3xl font-extrabold tabular-nums text-brand-orange">{formatearPrecio(totalConDescuento)}</dd>
                  </div>
                </dl>
              </div>

              <Button type="submit" variant="orange" className="min-h-14 w-full text-lg font-extrabold shadow-elevated" disabled={submitting}>
                {submitting ? <Spinner size="sm" /> : "Continuar al pago"}
              </Button>
            </CardContent>
          </Card>
        </aside>
      </form>
    </div>
  );
}
