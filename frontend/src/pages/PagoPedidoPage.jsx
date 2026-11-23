import { formatearFechaHora12 } from "@/utils/fechaHora";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate, Navigate } from "react-router-dom";
import { initMercadoPago, CardPayment } from "@mercadopago/sdk-react";
import { ShieldCheck, CreditCard, Smartphone, Banknote, ExternalLink, RefreshCw, Check, Lock, TriangleAlert } from "lucide-react";
import { pagoService } from "@/services/pagoService";
import { obtenerTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { useMercadoPagoSdk } from "@/hooks/useMercadoPagoSdk";
import { mensajeErrorPago } from "@/utils/erroresPago";
import { formatearPrecio } from "@/utils/formatters";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { InputCelular, InputDigitos } from "@/components/ui/InputCelular";
import { MODO_PRUEBA_PAGOS, DATOS_PRUEBA_YAPE, TARJETA_PRUEBA } from "@/utils/modoPrueba";
import { MENSAJE_CELULAR, esCelularDePrueba, esOtpValido, normalizarCelular } from "@/utils/peru";
import { FormField } from "@/components/ui/Label";
import { Alert, LoadingPage, Spinner } from "@/components/ui/Spinner";
import { Card, CardContent } from "@/components/ui/Card";
import { cn } from "@/lib/utils";

const CLAVE_MP = import.meta.env.VITE_MP_PUBLIC_KEY;
const FALTA_CLAVE_EN_DESARROLLO = Boolean(import.meta.env.DEV) && !CLAVE_MP;
if (CLAVE_MP) {
  initMercadoPago(CLAVE_MP, { locale: "es-PE" });
} else if (FALTA_CLAVE_EN_DESARROLLO) {
  console.warn("[pagos] Falta VITE_MP_PUBLIC_KEY en frontend/.env: el formulario de tarjeta y Yape no podrán cargar.");
}

// El formulario de tarjeta de Mercado Pago es un iframe externo: si no avisa que está listo en este tiempo, se ofrece reintentar.
const ESPERA_FORMULARIO_TARJETA_MS = 20000;
// Mercado Pago limita las cargas del Brick (HTTP 429 en api.mercadolibre.com/tracks): entre un intento y el siguiente se exige una espera.
const ESPERA_REINTENTO_MS = 10000;
const ESPERA_LIMITE_MS = 60000;
const MENSAJE_LIMITE_MP = "Demasiados intentos, espera unos minutos y vuelve a intentarlo";

/** Mercado Pago responde 429 con «Secure Fields failed after 3 tries»; el detalle llega en `status`, `message` o `cause`. */
function esLimiteMercadoPago(err) {
  let texto = "";
  try {
    texto = [err?.status, err?.message, JSON.stringify(err?.cause ?? "")].join(" ");
  } catch {
    texto = String(err?.message ?? "");
  }
  return /\b429\b|too many|secure fields failed/i.test(texto);
}

const METODOS = [
  { value: "TARJETA", label: "Tarjeta", descripcion: "Débito o crédito. El pago se procesa al instante.", icono: CreditCard },
  { value: "YAPE", label: "Yape", descripcion: "Paga con el código de aprobación de tu app.", icono: Smartphone },
  { value: "PAGOEFECTIVO", label: "PagoEfectivo", descripcion: "Genera un código y paga en efectivo en un agente o banco", icono: Banknote },
];

const EN_DESARROLLO = Boolean(import.meta.env.DEV);

/** Detalle legible de un error del Brick (tipo, mensaje y causa que devuelve Mercado Pago). Nunca incluye claves. */
function detalleErrorBrick(err) {
  if (!err) return "sin detalle";
  const partes = [err.type && `tipo=${err.type}`, err.message && `mensaje=${err.message}`, err.cause && `causa=${JSON.stringify(err.cause)}`];
  return partes.filter(Boolean).join(" · ") || String(err);
}

const CAMPO =
  "min-h-14 rounded-xl border-2 border-brand-accent bg-brand-surface px-4 text-base font-semibold shadow-card placeholder:font-medium placeholder:text-brand-ink/75 " +
  "hover:border-brand-brick focus:border-brand-brick focus:ring-4 focus:ring-brand-gold focus:ring-offset-0";

/**
 * /checkout/pago — RF-PAG-01, HU-26. Llega acá solo desde /pedido/confirmacion
 * (botón "Pagar ahora") o desde el seguimiento tras un pago FALLIDO
 * (HU-26 CA3, "reintentar sin recrear el pedido"). El código viaja por la
 * URL, pero el importe e identificador siempre se vuelven a leer desde la
 * API; así una recarga no pierde el flujo ni acepta un monto manipulable.
 */
export default function PagoPedidoPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const codigo = location.state?.codigo || new URLSearchParams(location.search).get("codigo");
  const tokenSeguimiento = obtenerTokenSeguimiento(codigo);
  const [pedido, setPedido] = useState(() =>
    location.state?.codigo
      ? { id: location.state.pedidoId, codigo: location.state.codigo, total: location.state.total }
      : null
  );
  const [cargandoPedido, setCargandoPedido] = useState(Boolean(codigo));
  const [errorPedido, setErrorPedido] = useState("");

  const [metodo, setMetodo] = useState("TARJETA");
  const [pagoFallido, setPagoFallido] = useState(null);
  const [errorGeneral, setErrorGeneral] = useState("");
  const [intentoTarjeta, setIntentoTarjeta] = useState(0);
  const [tarjetaLista, setTarjetaLista] = useState(false);
  const [tarjetaFallo, setTarjetaFallo] = useState(false);
  const [limiteMp, setLimiteMp] = useState(false);
  const [brickPermitido, setBrickPermitido] = useState(false);
  const [bloqueoHasta, setBloqueoHasta] = useState(0);
  const [ahora, setAhora] = useState(() => Date.now());
  const [instruccionesEfectivo, setInstruccionesEfectivo] = useState(null);
  const [procesandoYape, setProcesandoYape] = useState(false);
  const [telefono, setTelefono] = useState("");
  const [otp, setOtp] = useState("");
  const [erroresYape, setErroresYape] = useState({});
  const metodosRef = useRef(null);
  const { mp, error: errorSdk } = useMercadoPagoSdk();

  // El Brick de tarjeta se destruye y se vuelve a crear cuando cambia la identidad de `initialization`, `customization`
  // o de sus callbacks (su useEffect depende de ellos). Si se pasan literales nuevos en cada render, cualquier setState
  // (p. ej. `mp` al cargar el SDK, a ~100 ms) desmonta el Brick a medio cargar y Mercado Pago muestra «Ha ocurrido un
  // error». Por eso van memorizados y los callbacks son estables y leen el último manejador desde una referencia.
  const montoTarjeta = Number(pedido?.total);
  const inicializacionTarjeta = useMemo(() => ({ amount: montoTarjeta }), [montoTarjeta]);
  const personalizacionTarjeta = useMemo(() => ({ paymentMethods: { minInstallments: 1, maxInstallments: 1 } }), []);
  const manejadoresTarjeta = useRef({});
  const alEstarListaTarjeta = useCallback(() => {
    if (EN_DESARROLLO) console.info("[pagos] Card Payment Brick listo.");
    manejadoresTarjeta.current.onReady?.();
  }, []);
  const alFallarTarjeta = useCallback((err) => {
    if (EN_DESARROLLO) console.error("[pagos] Card Payment Brick onError:", detalleErrorBrick(err), err);
    manejadoresTarjeta.current.onError?.(err);
  }, []);
  const alEnviarTarjeta = useCallback((datos) => manejadoresTarjeta.current.onSubmit?.(datos), []);

  // React.StrictMode ejecuta cada efecto dos veces en desarrollo (monta, desmonta, monta). Si el Brick se montara en el primer
  // render, Mercado Pago recibiría dos cargas seguidas. Se difiere un tick: la limpieza simulada cancela el primero y solo el
  // segundo llega a montar el Brick, así que hay una única carga por visita en desarrollo y en producción.
  useEffect(() => {
    const id = window.setTimeout(() => setBrickPermitido(true), 0);
    return () => {
      window.clearTimeout(id);
      setBrickPermitido(false);
    };
  }, []);

  // Cuenta regresiva de la espera entre reintentos del formulario de tarjeta.
  useEffect(() => {
    if (bloqueoHasta <= Date.now()) return undefined;
    setAhora(Date.now());
    const id = window.setInterval(() => {
      const actual = Date.now();
      setAhora(actual);
      if (actual >= bloqueoHasta) window.clearInterval(id);
    }, 500);
    return () => window.clearInterval(id);
  }, [bloqueoHasta]);

  useEffect(() => {
    if (!codigo) return undefined;
    let activo = true;
    setCargandoPedido(true);
    pagoService
      .obtenerPorCodigo(codigo, tokenSeguimiento)
      .then((datos) => {
        if (!activo) return;
        setPedido(datos);
        setErrorPedido("");
      })
      .catch((err) => activo && setErrorPedido(getErrorMessage(err)))
      .finally(() => activo && setCargandoPedido(false));
    return () => {
      activo = false;
    };
  }, [codigo, tokenSeguimiento]);

  // Si el formulario de tarjeta no avisa que cargó, se muestra un mensaje claro en vez del cuadro genérico de Mercado Pago.
  useEffect(() => {
    if (metodo !== "TARJETA" || tarjetaLista || tarjetaFallo) return undefined;
    const id = window.setTimeout(() => setTarjetaFallo(true), ESPERA_FORMULARIO_TARJETA_MS);
    return () => window.clearTimeout(id);
  }, [metodo, tarjetaLista, tarjetaFallo, intentoTarjeta]);

  if (!codigo) return <Navigate to="/" replace />;
  if (cargandoPedido && !pedido) return <LoadingPage message="Recuperando tu pedido..." />;
  if (errorPedido && !pedido) {
    return (
      <div className="page-container max-w-lg mx-auto py-10">
        <Alert variant="error">{errorPedido}</Alert>
        <Button variant="outline" className="mt-4 w-full" onClick={() => navigate("/")}>
          Volver a la carta
        </Button>
      </div>
    );
  }

  const pedidoId = pedido?.id;
  const total = pedido?.total;
  if (!pedidoId || total == null) return <Navigate to="/" replace />;

  const items = pedido.items || [];
  const mensajeError = errorGeneral
    ? mensajeErrorPago(errorGeneral)
    : pagoFallido
      ? mensajeErrorPago(pagoFallido.codigo_error)
      : errorSdk
        ? mensajeErrorPago(errorSdk)
        : "";

  const segundosEspera = Math.max(0, Math.ceil((bloqueoHasta - ahora) / 1000));
  // «Reintentar» queda deshabilitado durante la espera y mientras el formulario aún está cargando.
  const reintentoBloqueado = metodo === "TARJETA" && (segundosEspera > 0 || (!tarjetaLista && !tarjetaFallo));
  const etiquetaReintentar = segundosEspera > 0 && metodo === "TARJETA" ? `Reintentar (${segundosEspera} s)` : "Reintentar";

  /** Vuelve a crear el Brick. Solo se llama por una acción explícita de la persona y respetando la espera mínima. */
  function reiniciarTarjeta() {
    if (Date.now() < bloqueoHasta) return;
    setBloqueoHasta(Date.now() + ESPERA_REINTENTO_MS);
    setTarjetaLista(false);
    setTarjetaFallo(false);
    setLimiteMp(false);
    setIntentoTarjeta((n) => n + 1);
  }

  // El Brick permanece montado (oculto) al cambiar de método: desmontarlo y recrearlo cada vez dispara más cargas contra Mercado Pago.
  function cambiarMetodo(nuevo) {
    setMetodo(nuevo);
    setPagoFallido(null);
    setErrorGeneral("");
  }

  function reintentar() {
    if (reintentoBloqueado) return;
    setPagoFallido(null);
    setErrorGeneral("");
    if (metodo === "TARJETA") reiniciarTarjeta();
  }

  function irAMetodos() {
    metodosRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    metodosRef.current?.querySelector("button")?.focus({ preventScroll: true });
  }

  /** Envía el intento a POST /api/pedidos/:id/pagos (RF-PAG-01, HU-26 CA1). */
  async function enviarPago({ metodo: metodoPago, token_pago }) {
    const pago = await pagoService.crear(pedidoId, { metodo: metodoPago, monto: total, token_pago });

    if (pago.estado === "FALLIDO") {
      setPagoFallido(pago);
      if (metodoPago === "TARJETA") reiniciarTarjeta();
      return;
    }

    if (metodoPago === "PAGOEFECTIVO" && pago.instrucciones_pago) {
      setInstruccionesEfectivo({ ...pago.instrucciones_pago, comprobante: pago.id });
      return;
    }

    // TARJETA/YAPE aprobados de inmediato, o PAGOEFECTIVO sin instrucciones
    // (no debería pasar en producción, pero no bloquea el seguimiento): el
    // pago queda PENDIENTE hasta que el webhook lo confirme (RF-PAG-02) — la
    // pantalla de seguimiento es la que muestra esa confirmación en vivo.
    navigate(`/pedido/${codigo}/seguimiento`, { replace: true, state: { pedidoId } });
  }

  manejadoresTarjeta.current = {
    onReady: () => setTarjetaLista(true),
    onSubmit: (formData) => handleSubmitTarjeta(formData),
    onError: (err) => {
      // Un error crítico desmonta el Brick y ahí se queda: no se recrea solo; la persona decide reintentar tras la espera.
      if (err?.type === "critical") {
        const limite = esLimiteMercadoPago(err);
        setLimiteMp(limite);
        setBloqueoHasta(Date.now() + (limite ? ESPERA_LIMITE_MS : ESPERA_REINTENTO_MS));
        setTarjetaFallo(true);
        return;
      }
      setErrorGeneral(getErrorMessage(err, "Revisa los datos de la tarjeta (número, vencimiento y código) e inténtalo de nuevo."));
    },
  };

  async function handleSubmitTarjeta(formData) {
    setErrorGeneral("");
    try {
      await enviarPago({ metodo: "TARJETA", token_pago: formData });
    } catch (err) {
      setErrorGeneral(getErrorMessage(err));
    }
  }

  async function handleSubmitYape(e) {
    e.preventDefault();
    if (!mp) return;
    // Producción: celular peruano (9 dígitos que empieza con 9) y OTP de 6 dígitos. En modo prueba también
    // se admiten los celulares de prueba de Mercado Pago (111111111 a 111111118).
    const celular = normalizarCelular(telefono) ?? (MODO_PRUEBA_PAGOS && esCelularDePrueba(telefono) ? telefono.replace(/\D/g, "") : null);
    const errores = {};
    if (!celular) errores.telefono = MENSAJE_CELULAR;
    if (!esOtpValido(otp)) errores.otp = "El código de aprobación tiene 6 dígitos.";
    setErroresYape(errores);
    if (Object.keys(errores).length > 0) return;
    setProcesandoYape(true);
    setErrorGeneral("");
    setPagoFallido(null);
    try {
      const yape = mp.yape({ otp: otp.trim(), phoneNumber: celular });
      const { id: token } = await yape.create();
      await enviarPago({
        metodo: "YAPE",
        token_pago: { token, payment_method_id: "yape", installments: 1 },
      });
    } catch (err) {
      setErrorGeneral(getErrorMessage(err, "No pudimos validar tu código de Yape. Genera uno nuevo en la app y vuelve a intentar."));
    } finally {
      setProcesandoYape(false);
    }
  }

  async function handleGenerarPagoEfectivo() {
    setProcesandoYape(true);
    setErrorGeneral("");
    setPagoFallido(null);
    try {
      await enviarPago({
        metodo: "PAGOEFECTIVO",
        token_pago: { payment_method_id: "pagoefectivo" },
      });
    } catch (err) {
      setErrorGeneral(getErrorMessage(err));
    } finally {
      setProcesandoYape(false);
    }
  }

  if (instruccionesEfectivo) {
    return (
      <div className="page-container max-w-lg mx-auto py-10">
        <Card>
          <CardContent className="pt-6 space-y-4 text-center">
            <Banknote className="h-10 w-10 text-brand-orange mx-auto" aria-hidden="true" />
            <h1 className="font-display text-2xl font-extrabold text-brand-ink">
              Paga tu pedido {codigo} con PagoEfectivo
            </h1>
            <p className="text-base text-brand-muted">
              Muestra este código en un agente o banco, o págalo desde el enlace de abajo. Tu pedido pasa a cocina
              automáticamente en cuanto se registre el pago.
            </p>
            {instruccionesEfectivo.referencia && (
              <p className="font-display text-3xl font-extrabold text-brand-orange tracking-wide py-2 break-all">
                {instruccionesEfectivo.referencia}
              </p>
            )}
            {instruccionesEfectivo.vencimiento && (
              <p className="text-sm text-brand-muted">
                Válido hasta {formatearFechaHora12(instruccionesEfectivo.vencimiento)}
              </p>
            )}
            {instruccionesEfectivo.url && (
              <a href={instruccionesEfectivo.url} target="_blank" rel="noopener noreferrer">
                <Button variant="orange" className="min-h-12 w-full">
                  <ExternalLink className="h-4 w-4" />
                  Ver instrucciones de pago
                </Button>
              </a>
            )}
            <Button
              variant="outline"
              className="min-h-12 w-full"
              onClick={() => navigate(`/pedido/${codigo}/seguimiento`, { state: { pedidoId } })}
            >
              Ir a seguimiento de mi pedido
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="page-container mx-auto max-w-5xl py-8">
      <div className="mb-6 text-center lg:text-left">
        <h1 className="font-display text-3xl font-extrabold text-brand-ink sm:text-4xl">Pagar pedido</h1>
        <p className="mt-1 text-base font-medium text-brand-muted">
          Código <span className="font-bold text-brand-brick">{codigo}</span>
        </p>
      </div>

      {MODO_PRUEBA_PAGOS && (
        <p
          role="status"
          data-modo-prueba
          className="mb-5 rounded-lg border border-brand-gold bg-brand-gold/20 px-3 py-2 text-center text-sm font-bold text-brand-ink lg:text-left"
        >
          Modo prueba: los pagos son simulados
        </p>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-start lg:gap-8">
        <aside className="order-first min-w-0 lg:order-last lg:sticky lg:top-24">
          <Card className="border-2 border-brand-line shadow-elevated">
            <CardContent className="space-y-4 p-5">
              <h2 className="font-display text-xl font-extrabold text-brand-ink">Tu pedido</h2>
              {items.length > 0 && (
                <ul className="space-y-1.5 text-base text-brand-ink">
                  {items.map((item) => (
                    <li key={item.id}>
                      {item.cantidad}x {item.nombre_producto}
                    </li>
                  ))}
                </ul>
              )}
              <div className="rounded-xl bg-brand-gold/20 p-4">
                <p className="text-sm font-bold uppercase tracking-wider text-brand-brick">Total a pagar</p>
                <p className="font-display text-4xl font-extrabold text-brand-orange" data-total-pago>
                  {formatearPrecio(total)}
                </p>
              </div>
              <p className="flex items-start gap-2 text-sm font-medium text-brand-muted">
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-brand-success" aria-hidden="true" />
                Pago seguro procesado por Mercado Pago. Nunca guardamos los datos de tu tarjeta.
              </p>
            </CardContent>
          </Card>
        </aside>

        <div className="min-w-0 space-y-5">
          <section aria-labelledby="metodo-title" className="space-y-3">
            <h2 id="metodo-title" className="font-display text-xl font-extrabold text-brand-ink sm:text-2xl">
              Elige cómo pagar
            </h2>
            <div ref={metodosRef} className="grid grid-cols-1 gap-3">
              {METODOS.map(({ value, label, descripcion, icono: Icono }) => {
                const elegido = metodo === value;
                return (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={elegido}
                    onClick={() => cambiarMetodo(value)}
                    className={cn(
                      "flex min-h-20 w-full items-center gap-4 rounded-xl border-2 p-4 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold",
                      elegido ? "border-brand-brick bg-brand-gold/20 shadow-card" : "border-brand-line bg-brand-surface hover:border-brand-accent"
                    )}
                  >
                    <span className={cn("flex h-12 w-12 shrink-0 items-center justify-center rounded-full", elegido ? "bg-brand-brick text-brand-surface" : "bg-brand-cream text-brand-brick")}>
                      <Icono className="h-6 w-6" aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-lg font-bold text-brand-ink">{label}</span>
                      <span className="block text-sm font-medium text-brand-muted">{descripcion}</span>
                    </span>
                    {elegido && <Check className="h-6 w-6 shrink-0 text-brand-brick" aria-hidden="true" />}
                  </button>
                );
              })}
            </div>
          </section>

          {mensajeError && (
            <Alert variant="error" data-error-pago>
              <p className="font-bold">No se pudo completar el pago</p>
              <p className="mt-1">{mensajeError}</p>
              <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                <Button type="button" variant="orange" className="min-h-11" onClick={reintentar} disabled={reintentoBloqueado}>
                  <RefreshCw className="h-4 w-4" aria-hidden="true" />
                  {etiquetaReintentar}
                </Button>
                <Button type="button" variant="outline" className="min-h-11 border-2" onClick={irAMetodos}>
                  Cambiar de método
                </Button>
              </div>
            </Alert>
          )}

          <Card>
            <CardContent className="space-y-4 p-5 sm:p-6">
              {metodo === "TARJETA" && MODO_PRUEBA_PAGOS && (
                <details data-ayuda-tarjeta-prueba className="rounded-lg border border-brand-line bg-brand-cream px-4 py-3 text-sm text-brand-ink">
                  <summary className="cursor-pointer font-bold">Datos de tarjeta de prueba</summary>
                  <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
                    <dt className="font-semibold">Tarjeta</dt>
                    <dd>Mastercard {TARJETA_PRUEBA.numero}</dd>
                    <dt className="font-semibold">Vencimiento</dt>
                    <dd>{TARJETA_PRUEBA.vencimiento}</dd>
                    <dt className="font-semibold">Código (CVV)</dt>
                    <dd>{TARJETA_PRUEBA.cvv}</dd>
                    <dt className="font-semibold">Titular</dt>
                    <dd>{TARJETA_PRUEBA.titular}</dd>
                    <dt className="font-semibold">Documento</dt>
                    <dd>{TARJETA_PRUEBA.documento}</dd>
                  </dl>
                </details>
              )}

              <div hidden={metodo !== "TARJETA"}>
                {tarjetaFallo ? (
                  <div className="space-y-3 text-center" data-tarjeta-fallo>
                    <TriangleAlert className="mx-auto h-9 w-9 text-brand-warning" aria-hidden="true" />
                    <p className="font-display text-xl font-extrabold text-brand-ink">No pudimos cargar el formulario de tarjeta</p>
                    <p className="text-base text-brand-muted" role={limiteMp ? "alert" : undefined}>
                      {limiteMp ? `${MENSAJE_LIMITE_MP}, o paga con Yape o PagoEfectivo.` : "Revisa tu conexión y vuelve a intentarlo, o paga con Yape o PagoEfectivo."}
                    </p>
                    {FALTA_CLAVE_EN_DESARROLLO && (
                      <p className="text-xs text-brand-muted">Desarrollo: falta VITE_MP_PUBLIC_KEY en frontend/.env.</p>
                    )}
                    <div className="flex flex-col gap-2 sm:flex-row sm:justify-center">
                      <Button type="button" variant="orange" className="min-h-11" onClick={reiniciarTarjeta} disabled={segundosEspera > 0}>
                        <RefreshCw className="h-4 w-4" aria-hidden="true" />
                        {etiquetaReintentar}
                      </Button>
                      <Button type="button" variant="outline" className="min-h-11 border-2" onClick={irAMetodos}>
                        Usar otro método
                      </Button>
                    </div>
                  </div>
                ) : (
                  brickPermitido && (
                    <CardPayment
                      key={intentoTarjeta}
                      initialization={inicializacionTarjeta}
                      customization={personalizacionTarjeta}
                      onReady={alEstarListaTarjeta}
                      onSubmit={alEnviarTarjeta}
                      onError={alFallarTarjeta}
                    />
                  )
                )}
              </div>

              {metodo === "YAPE" && (
                <form onSubmit={handleSubmitYape} noValidate className="space-y-4">
                  <p className="text-base text-brand-muted">
                    Abre tu app de Yape, genera un código de aprobación y complétalo acá.
                  </p>
                  {MODO_PRUEBA_PAGOS && (
                    <Button
                      type="button"
                      variant="outline"
                      className="min-h-11 w-full border-2"
                      onClick={() => {
                        setTelefono("111 111 111");
                        setOtp(DATOS_PRUEBA_YAPE.otp);
                        setErroresYape({});
                      }}
                    >
                      Rellenar datos de prueba
                    </Button>
                  )}
                  <FormField label="Número de celular" required error={erroresYape.telefono}>
                    <InputCelular value={telefono} onChange={(e) => setTelefono(e.target.value)} required className={CAMPO} />
                  </FormField>
                  <FormField label="Código de aprobación (OTP)" required error={erroresYape.otp}>
                    <InputDigitos maximo={6} placeholder="123456" value={otp} onChange={(e) => setOtp(e.target.value)} required className={CAMPO} />
                  </FormField>
                  <Button type="submit" variant="orange" className="min-h-14 w-full text-lg font-extrabold" disabled={!mp || procesandoYape}>
                    {procesandoYape ? <Spinner size="sm" /> : "Pagar con Yape"}
                  </Button>
                </form>
              )}

              {metodo === "PAGOEFECTIVO" && (
                <div className="space-y-4 text-center">
                  <p className="text-base text-brand-muted">
                    Generas un código para pagar en efectivo en un agente o banco. Tu pedido queda reservado, pero pasa a
                    cocina recién cuando se registre el pago.
                  </p>
                  <Button variant="orange" className="min-h-14 w-full text-lg font-extrabold" onClick={handleGenerarPagoEfectivo} disabled={procesandoYape}>
                    {procesandoYape ? <Spinner size="sm" /> : "Generar código de pago"}
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>

          <p className="flex items-center justify-center gap-1.5 text-center text-sm font-medium text-brand-muted">
            <Lock className="h-4 w-4" aria-hidden="true" />
            Conexión segura · tus datos viajan cifrados
          </p>
          {FALTA_CLAVE_EN_DESARROLLO && !tarjetaFallo && (
            <p className="text-center text-xs text-brand-muted">Desarrollo: falta VITE_MP_PUBLIC_KEY en frontend/.env.</p>
          )}
        </div>
      </div>
    </div>
  );
}
