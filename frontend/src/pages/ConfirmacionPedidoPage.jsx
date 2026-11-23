import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, Navigate } from "react-router-dom";
import { Bike, CheckCircle2, CreditCard, MapPin, Search, Store } from "lucide-react";
import { pagoService } from "@/services/pagoService";
import { obtenerTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { useSedeStore } from "@/store/sedeStore";
import { formatearPrecio } from "@/utils/formatters";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Alert, LoadingPage } from "@/components/ui/Spinner";
import { BotonCopiarCodigo } from "@/components/pedido/BotonCopiarCodigo";

const PASOS = [
  { icono: CreditCard, titulo: "Paga tu pedido", texto: "Con tarjeta, Yape o PagoEfectivo. Pasa a cocina cuando se registre el pago." },
  { icono: Search, titulo: "Sigue tu pedido", texto: "Mira en vivo cuándo lo preparan y cuándo está listo." },
];

/**
 * /pedido/confirmacion — se llega acá solo justo después de confirmar un
 * pedido en /checkout (HU-19 CA3). El código viaja en la URL, y la pantalla
 * recupera los datos desde la API al recargar: para invitados usa el token de
 * seguimiento local; para clientes autenticados Axios envía su JWT.
 */
export default function ConfirmacionPedidoPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const sede = useSedeStore((estado) => estado.sede);
  const codigo = location.state?.codigo || new URLSearchParams(location.search).get("codigo");
  const tokenSeguimiento = obtenerTokenSeguimiento(codigo);
  const [pedido, setPedido] = useState(() =>
    location.state?.codigo ? { ...location.state, id: location.state.id } : null
  );
  const [loading, setLoading] = useState(Boolean(codigo));
  const [error, setError] = useState("");

  useEffect(() => {
    if (!codigo) return undefined;
    let activo = true;
    setLoading(true);
    pagoService
      .obtenerPorCodigo(codigo, tokenSeguimiento)
      .then((datos) => {
        if (!activo) return;
        setPedido(datos);
        setError("");
      })
      .catch((err) => activo && setError(getErrorMessage(err)))
      .finally(() => activo && setLoading(false));
    return () => {
      activo = false;
    };
  }, [codigo, tokenSeguimiento]);

  if (!codigo) return <Navigate to="/" replace />;
  if (loading && !pedido) return <LoadingPage message="Recuperando tu pedido..." />;
  if (error && !pedido) {
    return (
      <div className="page-container max-w-md mx-auto py-16">
        <Alert variant="error">{error}</Alert>
        <Link to="/" className="mt-4 block text-center text-brand-orange">
          ← Volver a la carta
        </Link>
      </div>
    );
  }

  const pedidoActual = pedido || location.state;
  const { id, total, modalidad } = pedidoActual;
  const items = pedidoActual.items || [];
  const esDelivery = modalidad === "DELIVERY";
  const sedeDelPedido = sede && (!pedidoActual.sede_id || pedidoActual.sede_id === sede.id) ? sede : null;
  const IconoEntrega = esDelivery ? Bike : Store;

  return (
    <div className="page-container mx-auto max-w-2xl space-y-6 py-10 sm:py-14">
      <div className="text-center">
        <div
          data-animar-entrada
          className="mx-auto mb-5 flex h-20 w-20 items-center justify-center rounded-full bg-brand-success/15 ring-8 ring-brand-success/10"
        >
          <CheckCircle2 className="h-11 w-11 text-brand-success" aria-hidden="true" />
        </div>
        <h1 className="font-display text-3xl font-extrabold text-brand-ink sm:text-4xl">¡Pedido recibido!</h1>
        <p className="mt-2 text-base font-medium text-brand-muted">
          Tu pedido de {esDelivery ? "delivery" : "recojo en sede"} fue registrado correctamente.
        </p>
      </div>

      <Card className="border-2 border-brand-accent bg-brand-gold/15 shadow-elevated">
        <CardContent className="flex flex-col items-center gap-3 p-5 text-center sm:p-6">
          <p className="text-sm font-bold uppercase tracking-wider text-brand-brick">Código de tu pedido</p>
          <p className="break-all font-display text-4xl font-extrabold tracking-wider text-brand-brick sm:text-5xl" data-codigo-pedido>
            {codigo}
          </p>
          <BotonCopiarCodigo codigo={codigo} className="w-full sm:w-auto" />
          <p className="text-sm font-medium text-brand-muted">Guárdalo: es tu clave para hacer seguimiento a tu pedido.</p>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="space-y-4 p-5 sm:p-6">
          <h2 className="font-display text-xl font-extrabold text-brand-ink">Resumen del pedido</h2>
          {items.length > 0 && (
            <ul className="space-y-2 text-base">
              {items.map((item) => (
                <li key={item.id} className="flex justify-between gap-4">
                  <span className="min-w-0">
                    {item.cantidad}x {item.nombre_producto}
                  </span>
                  <span className="shrink-0 font-semibold">{formatearPrecio(item.subtotal)}</span>
                </li>
              ))}
            </ul>
          )}
          <div className="flex items-start gap-3 rounded-xl bg-brand-cream p-3 text-base">
            <IconoEntrega className="mt-0.5 h-5 w-5 shrink-0 text-brand-brick" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-bold text-brand-ink">{esDelivery ? "Delivery a domicilio" : "Recojo en sede"}</p>
              {esDelivery && pedidoActual.direccion_entrega ? (
                <p className="flex items-start gap-1 break-words text-brand-muted">
                  <MapPin className="mt-1 h-4 w-4 shrink-0" aria-hidden="true" />
                  {pedidoActual.direccion_entrega}
                </p>
              ) : (
                sedeDelPedido && (
                  <p className="break-words text-brand-muted">
                    {sedeDelPedido.nombre}
                    {sedeDelPedido.direccion ? ` · ${sedeDelPedido.direccion}` : ""}
                  </p>
                )
              )}
            </div>
          </div>
          {total != null && (
            <div className="flex items-baseline justify-between border-t border-brand-line pt-3">
              <span className="font-display text-lg font-extrabold text-brand-ink">Total</span>
              <span className="font-display text-3xl font-extrabold text-brand-orange">{formatearPrecio(total)}</span>
            </div>
          )}
        </CardContent>
      </Card>

      <section aria-labelledby="siguientes-pasos">
        <h2 id="siguientes-pasos" className="mb-3 font-display text-xl font-extrabold text-brand-ink">
          Qué sigue
        </h2>
        <ol className="space-y-3">
          {PASOS.map(({ icono: Icono, titulo, texto }, i) => (
            <li key={titulo} className="flex items-start gap-3 rounded-xl border border-brand-line bg-brand-surface p-4">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-brand-brick text-brand-surface">
                <Icono className="h-5 w-5" aria-hidden="true" />
              </span>
              <span>
                <span className="block text-base font-bold text-brand-ink">
                  {i + 1}. {titulo}
                </span>
                <span className="block text-sm font-medium text-brand-muted">{texto}</span>
              </span>
            </li>
          ))}
        </ol>
      </section>

      <div className="flex flex-col gap-3">
        <Button
          variant="orange"
          className="min-h-14 w-full text-lg font-extrabold"
          onClick={() =>
            navigate(`/checkout/pago?codigo=${encodeURIComponent(codigo)}`, {
              state: { pedidoId: id, codigo, total },
            })
          }
        >
          Pagar ahora
        </Button>
        <Link to={`/pedido/${encodeURIComponent(codigo)}/seguimiento`} state={{ pedidoId: id }}>
          <Button variant="outline" className="min-h-12 w-full border-2 border-brand-accent text-base font-bold">
            Ver seguimiento
          </Button>
        </Link>
        <Link to="/" className="text-center text-base font-semibold text-brand-brick underline underline-offset-4">
          Volver a la carta
        </Link>
      </div>
    </div>
  );
}
