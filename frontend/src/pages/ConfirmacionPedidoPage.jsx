import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, Navigate } from "react-router-dom";
import { ArrowLeft, Bike, CheckCircle2, Clock, CreditCard, MapPin, ReceiptText, Search, ShoppingBag, Store } from "lucide-react";
import { pagoService } from "@/services/pagoService";
import { obtenerTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { useSedeStore } from "@/store/sedeStore";
import { formatearPrecio } from "@/utils/formatters";
import { Button } from "@/components/ui/Button";
import { formatearHorario12 } from "@/utils/fechaHora";
import { Alert, LoadingPage } from "@/components/ui/Spinner";
import { BotonCopiarCodigo } from "@/components/pedido/BotonCopiarCodigo";

import { accionPagoPedido } from "@/utils/seguimientoPedido";
import "./confirmacion-pedido.css";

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
        <Link to="/#carta" className="mt-4 block text-center text-brand-orange">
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
  const direccion = esDelivery
    ? pedidoActual.direccion_entrega
    : [sedeDelPedido?.nombre, sedeDelPedido?.direccion].filter(Boolean).join(" · ");
  const horario = esDelivery ? "" : formatearHorario12(sedeDelPedido?.hora_apertura, sedeDelPedido?.hora_cierre);
  const accionPago = accionPagoPedido(pedidoActual);
  const pagoPendiente = accionPago && accionPago !== "REINTENTAR";

  return (
    <div className="confirmacion-pedido">
      <header className="confirmacion-cabecera">
        <div className="confirmacion-ancho confirmacion-titulo">
          <div className="confirmacion-sello" data-animar-entrada>
            <CheckCircle2 aria-hidden="true" />
          </div>
          <div>
            <h1>¡Pedido recibido!</h1>
            <p>Tu pedido de {esDelivery ? "delivery" : "recojo en sede"} fue registrado correctamente.</p>
          </div>
          <svg className="confirmacion-montanas" viewBox="0 0 360 110" fill="none" aria-hidden="true">
            <path d="M1 100 63 67l23 8 48-39 29 16 42-23 19 8 47-34 88 96M108 60l26-24-10 30 19-11 19 13m56-20 53-45-15 31 14-12 24 28 16 5 24 24M21 96l43-29-8 21 17-10 21 12m82-30 30-30-9 29 11-9 17 13m17 7 14-14 23 27" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
          </svg>
        </div>
      </header>

      <div className="confirmacion-ancho confirmacion-grilla">
        <div className="confirmacion-columna">
          <section className="confirmacion-panel confirmacion-codigo" aria-labelledby="confirmacion-codigo-titulo">
            <h2 id="confirmacion-codigo-titulo">Código de tu pedido</h2>
            <div className="confirmacion-codigo-fila">
              <p data-codigo-pedido>{codigo}</p>
              <BotonCopiarCodigo codigo={codigo} />
            </div>
            <p>Guarda el código para identificar tu pedido en el seguimiento.</p>
          </section>

          <section className="confirmacion-panel confirmacion-resumen" aria-labelledby="confirmacion-resumen-titulo">
            <h2 id="confirmacion-resumen-titulo"><ShoppingBag aria-hidden="true" /> Resumen del pedido</h2>
            {items.length > 0 && (
              <ul>
                {items.map((item) => (
                  <li key={item.id}>
                    <span className="confirmacion-cantidad">{item.cantidad}x</span>
                    <span>{item.nombre_producto}</span>
                    <strong>{formatearPrecio(item.subtotal)}</strong>
                  </li>
                ))}
              </ul>
            )}
            {loading && items.length === 0 && <p role="status">Cargando los platillos de tu pedido…</p>}
            {error && <Alert variant="error">{error}</Alert>}
          </section>
        </div>

        <aside className="confirmacion-columna" aria-label="Entrega, total y acciones del pedido">
          <section className="confirmacion-panel confirmacion-detalles" aria-labelledby="confirmacion-detalles-titulo">
            <h2 id="confirmacion-detalles-titulo"><IconoEntrega aria-hidden="true" /> Detalles del pedido</h2>
            <p><strong>{esDelivery ? "Delivery a domicilio" : "Recojo en sede"}</strong></p>
            {direccion && <p><MapPin aria-hidden="true" /> {direccion}</p>}
            {horario && <p><Clock aria-hidden="true" /> <span>Horario de atención · {horario}</span></p>}
            {pagoPendiente && <span className="confirmacion-pendiente">Pago pendiente</span>}
          </section>

          {total != null && (
            <section className="confirmacion-panel confirmacion-importes" aria-labelledby="confirmacion-total-titulo">
              <h2 id="confirmacion-total-titulo"><ReceiptText aria-hidden="true" /> Total del pedido</h2>
              <dl>
                {pedidoActual.subtotal != null && (
                  <div><dt>Subtotal</dt><dd>{formatearPrecio(pedidoActual.subtotal)}</dd></div>
                )}
                {pedidoActual.descuento > 0 && (
                  <div><dt>Descuento</dt><dd>−{formatearPrecio(pedidoActual.descuento)}</dd></div>
                )}
                {pedidoActual.costo_delivery > 0 && (
                  <div><dt>Delivery</dt><dd>{formatearPrecio(pedidoActual.costo_delivery)}</dd></div>
                )}
                <div className="confirmacion-total"><dt>Total</dt><dd>{formatearPrecio(total)}</dd></div>
              </dl>
            </section>
          )}

          <div className="confirmacion-acciones">
            {accionPago && <Button
              type="button"
              variant="orange"
              className="confirmacion-pagar"
              onClick={() =>
                navigate(`/checkout/pago?codigo=${encodeURIComponent(codigo)}`, {
                  state: { pedidoId: id, codigo, total },
                })
              }
            >
              <CreditCard aria-hidden="true" />
              {accionPago === "INSTRUCCIONES" ? "Ver instrucciones" : accionPago === "CONSULTAR"
                ? "Consultar estado" : accionPago === "REINTENTAR" ? "Reintentar pago" : "Pagar ahora"}
            </Button>}
            <Link
              className="confirmacion-seguir"
              to={`/pedido/${encodeURIComponent(codigo)}/seguimiento`}
              state={{ pedidoId: id }}
            >
              <Search aria-hidden="true" /> Ver seguimiento
            </Link>
            <Link to="/#carta" className="confirmacion-volver">
              <ArrowLeft aria-hidden="true" /> Volver a la carta
            </Link>
          </div>
        </aside>

        <section className="confirmacion-pasos" aria-labelledby="siguientes-pasos">
          <h2 id="siguientes-pasos">Qué sigue</h2>
          <ol>
            {PASOS.map(({ icono: Icono, titulo, texto }) => (
              <li key={titulo}>
                <Icono aria-hidden="true" />
                <div><strong>{titulo}</strong><p>{texto}</p></div>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}
