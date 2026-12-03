import { ImagenProducto } from "@/components/ui/ImagenProducto";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@/utils/zodResolver";
import {
  ArrowLeft,
  Bike,
  Check,
  Clock,
  MapPin,
  Minus,
  Plus,
  ReceiptText,
  ShoppingCart,
  Store,
  Trash2,
  UtensilsCrossed,
} from "lucide-react";
import { claveCheckout } from "@/utils/checkoutIdempotente";
import { construirCheckoutSchema } from "@/schemas/checkoutSchema";
import { pedidoService } from "@/services/pedidoService";
import { guardarTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { useSedeStore } from "@/store/sedeStore";
import { useCarritoStore } from "@/store/carritoStore";
import { formatearPrecio } from "@/utils/formatters";
import { formatearHorario12 } from "@/utils/fechaHora";
import { hayAviso } from "@/utils/repetirPedido";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input, Textarea } from "@/components/ui/Input";
import { InputCelular } from "@/components/ui/InputCelular";
import { FormField } from "@/components/ui/Label";
import { Alert, Spinner } from "@/components/ui/Spinner";
import { CuponCheckout } from "@/components/fidelizacion/CuponCheckout";
import { BotonUbicacion } from "@/components/pedido/BotonUbicacion";
import { PlatilloSinFoto } from "@/components/carta/PlatilloSinFoto";
import { cn } from "@/lib/utils";
import "./carrito-diseno.css";

// Mismo estilo notorio que los filtros de la carta: borde terracota, más alto y letra grande.
const campo = (error) =>
  cn(
    "min-h-14 rounded-xl border-2 bg-brand-surface px-4 text-base font-semibold shadow-card transition duration-150 placeholder:font-medium placeholder:text-brand-ink/75",
    error
      ? "border-brand-error focus:border-brand-error focus:ring-brand-error"
      : "border-brand-accent hover:border-brand-brick focus:border-brand-brick focus:ring-4 focus:ring-brand-gold focus:ring-offset-0"
  );

const TITULO_SECCION = "font-display text-xl font-extrabold text-brand-ink sm:text-2xl";

function EncabezadoCarrito() {
  return (
    <header className="carrito-encabezado">
      <svg className="carrito-montanas" viewBox="0 0 360 110" fill="none" aria-hidden="true">
        <path d="M1 100 63 67l23 8 48-39 29 16 42-23 19 8 47-34 88 96M108 60l26-24-10 30 19-11 19 13m56-20 53-45-15 31 14-12 24 28 16 5 24 24M21 96l43-29-8 21 17-10 21 12m82-30 30-30-9 29 11-9 17 13m17 7 14-14 23 27" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
      </svg>
      <ShoppingCart aria-hidden="true" />
      <h1>Tu <span>carrito</span></h1>
      <p>Revisa tu pedido, ajusta las cantidades y finaliza tu compra.</p>
    </header>
  );
}

/** Fila de platillo con cantidad editable y nota opcional. */
function ItemCarrito({ item, onActualizarCantidad, onActualizarNota, onQuitar }) {
  const notaId = "nota-" + item.productoId;
  const [notaAbierta, setNotaAbierta] = useState(Boolean(item.nota));

  return (
    <li className="carrito-item">
      <ImagenProducto
        url={item.imagenUrl}
        alt={item.nombre}
        ancho={320}
        proporcion={null}
        className="carrito-item-foto"
        forzarCover
        fallback={<PlatilloSinFoto compacto />}
      />

      <div className="carrito-item-texto">
        <p>{item.nombre}</p>
        <small>{formatearPrecio(item.precio)} c/u</small>
      </div>

      <div className="carrito-item-controles">
        <strong className="carrito-item-precio">{formatearPrecio(item.precio * item.cantidad)}</strong>
        <div className="carrito-cantidad">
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
          <span aria-live="polite">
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
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="carrito-quitar"
          onClick={() => onQuitar(item.productoId)}
          aria-label={"Quitar " + item.nombre}
        >
          <Trash2 className="h-5 w-5" aria-hidden="true" />
        </Button>
      </div>

      <div className="carrito-item-nota">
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
            className="carrito-texto-enlace"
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
 * En escritorio el resumen acompaña la lista de platos y el formulario.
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
  const { sedeId, sede } = useSedeStore();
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
      const intento = await claveCheckout(payload, useAuthStore.getState().usuario?.id ?? null);
      const pedido = await pedidoService.crear(payload, intento.clave);

      if (pedido.token_seguimiento) {
        guardarTokenSeguimiento(pedido.codigo, pedido.token_seguimiento);
      }

      pedidoConfirmadoRef.current = true;
      vaciarCarrito();
      intento.limpiar();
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
      <div className="carrito-pagina">
        <EncabezadoCarrito />
        <div className="carrito-contenido">
          <Card className="carrito-vacio">
            <span className="carrito-vacio-icono"><ShoppingCart aria-hidden="true" /></span>
            <h2>Tu carrito está vacío</h2>
            <p>Agrega platillos desde la carta para armar tu pedido.</p>
            <Link to="/#carta" className="carrito-accion">Ver la carta</Link>
          </Card>
        </div>
      </div>
    );
  }

  if (!pedidoConfirmadoRef.current && !sedeId) return null;

  const totalConDescuento = subtotalActual - (cupon ? cupon.descuento : 0);
  const totalPlatillos = items.reduce((suma, item) => suma + item.cantidad, 0);
  const horario = formatearHorario12(sede?.hora_apertura, sede?.hora_cierre);

  return (
    <div className="carrito-pagina">
      <EncabezadoCarrito />
      <div className="carrito-contenido">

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

        <form onSubmit={handleSubmit(onConfirmar)} className="carrito-grilla">
          <div className="carrito-columna">
            <Card className="carrito-panel">
              <div className="carrito-panel-titulo">
                <h2 aria-label={`Tu pedido: Platillos seleccionados (${totalPlatillos})`}>
                  <UtensilsCrossed aria-hidden="true" />
                  Platillos seleccionados ({totalPlatillos})
                </h2>
                <button type="button" onClick={vaciarCarrito} className="carrito-texto-enlace">
                  Vaciar carrito
                </button>
              </div>
              <ul className="carrito-lista" aria-label="Platillos de tu pedido">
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
              <Link to="/#carta" className="carrito-texto-enlace carrito-volver">
                <ArrowLeft aria-hidden="true" /> Seguir comprando
              </Link>
            </Card>

            <a href="#tu-pedido" className="carrito-salto">
              <span>{formatearPrecio(totalConDescuento)}</span>
              <span className="carrito-texto-enlace">Ver tu pedido</span>
            </a>

            <Card className="carrito-panel">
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

            <Card className="carrito-panel">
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

          <aside id="tu-pedido" className="carrito-resumen" aria-labelledby="carrito-resumen-titulo" tabIndex={-1}>
            <Card className="carrito-panel">
              <h2 id="carrito-resumen-titulo" className="carrito-resumen-titulo">
                <ReceiptText aria-hidden="true" /> Resumen del pedido
              </h2>
              <CardContent className="carrito-resumen-cuerpo">

                {esCliente && (
                  <CuponCheckout
                    subtotal={subtotalActual}
                    aplicado={cupon}
                    onAplicar={setCupon}
                    onQuitar={() => setCupon(null)}
                  />
                )}

                <dl className="carrito-totales">
                  <div>
                    <dt>Subtotal <small>({totalPlatillos} {totalPlatillos === 1 ? "platillo" : "platillos"})</small></dt>
                    <dd>{formatearPrecio(subtotalActual)}</dd>
                  </div>
                  {cupon && (
                    <div className="flex justify-between text-brand-success" data-descuento-cupon>
                      <dt>Descuento ({cupon.codigo})</dt>
                      <dd className="font-semibold tabular-nums">−{formatearPrecio(cupon.descuento)}</dd>
                    </div>
                  )}
                  <div>
                    <dt>Envío</dt>
                    <dd>{modalidad === "DELIVERY" ? "Se calcula al confirmar" : "Sin costo"}</dd>
                  </div>
                  <div className="carrito-total">
                    <dt>{modalidad === "DELIVERY" ? "Total sin envío" : "Total a pagar"}</dt>
                    <dd>{formatearPrecio(totalConDescuento)}</dd>
                  </div>
                </dl>

                <Button type="submit" variant="orange" className="carrito-accion w-full" disabled={submitting}>
                  {submitting ? <Spinner size="sm" /> : <><ShoppingCart aria-hidden="true" /> Continuar al pago</>}
                </Button>

                {sede?.nombre && (
                  <div className="carrito-sede">
                    <div>
                      <MapPin aria-hidden="true" />
                      <p><strong>{modalidad === "DELIVERY" ? "Preparado en" : "Recoger en"}: {sede.nombre}</strong>{sede.direccion && <span>{sede.direccion}</span>}</p>
                    </div>
                    {horario && (
                      <div>
                        <Clock aria-hidden="true" />
                        <p><strong>Horario de atención</strong><span>{horario}</span></p>
                      </div>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          </aside>
        </form>
      </div>
    </div>
  );
}
