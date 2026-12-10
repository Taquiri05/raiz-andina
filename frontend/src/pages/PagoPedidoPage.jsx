import { formatearFechaHora12 } from "@/utils/fechaHora";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate, Navigate } from "react-router-dom";
import { initMercadoPago, CardPayment } from "@mercadopago/sdk-react";
import { ShieldCheck, CreditCard, Smartphone, Banknote, ExternalLink, RefreshCw, Check, Lock, TriangleAlert, ReceiptText } from "lucide-react";
import { pagoService } from "@/services/pagoService";
import { obtenerTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { useMercadoPagoSdk } from "@/hooks/useMercadoPagoSdk";
import { mensajeErrorPago } from "@/utils/erroresPago";
import { formatearPrecio } from "@/utils/formatters";
import { Button } from "@/components/ui/Button";
import { InputCelular, InputDigitos } from "@/components/ui/InputCelular";
import { MODO_PRUEBA_PAGOS, DATOS_PRUEBA_YAPE, TARJETA_PRUEBA } from "@/utils/modoPrueba";
import { MENSAJE_CELULAR, esCelularDePrueba, esOtpValido, normalizarCelular } from "@/utils/peru";
import { FormField } from "@/components/ui/Label";
import { Alert, LoadingPage, Spinner } from "@/components/ui/Spinner";
import { Card, CardContent } from "@/components/ui/Card";
import { accionPagoPedido } from "@/utils/seguimientoPedido";
import { imagenResponsiva } from "@/utils/imagenes";
import { useSedeStore } from "@/store/sedeStore";
import "./pago-pedido.css";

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
];

const LOGOS_TARJETAS = [
  { nombre: "Visa", archivo: "visa.png" },
  { nombre: "Mastercard", archivo: "mastercard.jpg" },
  { nombre: "American Express", archivo: "amex.jpg" },
  { nombre: "Diners Club", archivo: "diners.png" },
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

function EncabezadoPago({ titulo, codigo, descripcion, icono: Icono = CreditCard }) {
  return (
    <header className="pago-cabecera">
      <div className="pago-ancho pago-titulo">
        {!descripcion && <span className="pago-sello"><Icono aria-hidden="true" /></span>}
        <div>
          <h1>{descripcion && <Icono aria-hidden="true" />}{titulo}</h1>
          {descripcion && <p className="pago-subtitulo">{descripcion}</p>}
          {codigo && <p>Código de pedido <strong>{codigo}</strong></p>}
        </div>
      </div>
    </header>
  );
}

function AvisoModoPago() {
  if (!MODO_PRUEBA_PAGOS) return null;
  return (
    <p className="pago-modo-prueba" role="status" data-modo-prueba>
      <TriangleAlert aria-hidden="true" /> Modo prueba: los pagos son simulados
    </p>
  );
}

/**
 * /checkout/pago — RF-PAG-01, HU-26. Llega acá solo desde /pedido/confirmacion
 * (botón "Pagar ahora") o desde el seguimiento tras un pago FALLIDO
 * (HU-26 CA3, "reintentar sin recrear el pedido"). El código viaja por la
 * URL, pero el importe e identificador siempre se vuelven a leer desde la
 * API; así una recarga no pierde el flujo ni acepta un monto manipulable.
 */
export default function PagoPedidoPage() {
  const location = useLocation();
  const sede = useSedeStore((estado) => estado.sede);
  const navigate = useNavigate();
  const parametros = new URLSearchParams(location.search);
  const codigo = location.state?.codigo || parametros.get("codigo");
  const seguimiento = parametros.get("origen") === "takeaway"
    ? "/takeaway/estado/" + encodeURIComponent(codigo)
    : "/pedido/" + encodeURIComponent(codigo) + "/seguimiento";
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
      <div className="pago-pagina">
        <EncabezadoPago titulo="Pagar pedido" />
        <div className="pago-ancho pago-estado">
          <Alert variant="error">{errorPedido}</Alert>
          <Button variant="outline" className="pago-accion-secundaria" onClick={() => navigate("/#carta")}>
            Volver a la carta
          </Button>
        </div>
      </div>
    );
  }

  const pedidoId = pedido?.id;
  const total = pedido?.total;
  if (!pedidoId || total == null) return <Navigate to="/" replace />;

  const items = pedido.items || [];
  const portadaUrl = sede?.portadas?.[0]?.url ?? sede?.portada_url;
  const portada = portadaUrl ? imagenResponsiva(portadaUrl, 1600) : null;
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
    const pago = await pagoService.crear(pedidoId, { metodo: metodoPago, monto: total, token_pago }, tokenSeguimiento);

    if (pago.estado === "FALLIDO") {
      setPagoFallido(pago);
      if (metodoPago === "TARJETA") reiniciarTarjeta();
      return;
    }

    // El seguimiento muestra el resultado verificado por el backend.
    navigate(seguimiento, { replace: true, state: { pedidoId } });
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

  const accionPago = accionPagoPedido(pedido);

  async function consultarInstrucciones() {
    setProcesandoYape(true);
    setErrorGeneral("");
    try {
      const datos = await pagoService.instrucciones(pedidoId, tokenSeguimiento);
      setInstruccionesEfectivo(datos.instrucciones_pago);
      if (!datos.instrucciones_pago) {
        setErrorGeneral("El ticket aún no está disponible. Consulta el estado del mismo pedido.");
      }
    } catch (err) {
      setErrorGeneral(getErrorMessage(err));
    } finally {
      setProcesandoYape(false);
    }
  }

  if (instruccionesEfectivo || accionPago === "INSTRUCCIONES") {
    return (
      <div className="pago-pagina">
        <EncabezadoPago titulo="Instrucciones del ticket existente" codigo={codigo} icono={Banknote} />
        <div className="pago-ancho pago-estado">
          <AvisoModoPago />
          <section className="pago-panel pago-instrucciones" aria-labelledby="pago-instrucciones-titulo">
            <h2 id="pago-instrucciones-titulo">Instrucciones de pago</h2>
            <p>
              Muestra este código en un agente o banco, o págalo desde el enlace de abajo. Tu pedido pasa a cocina
              automáticamente en cuanto se registre el pago.
            </p>
            {errorGeneral && <Alert variant="error">{errorGeneral}</Alert>}
            {!instruccionesEfectivo && (
              <Button type="button" onClick={consultarInstrucciones} disabled={procesandoYape}>
                {procesandoYape ? "Consultando…" : "Recuperar instrucciones"}
              </Button>
            )}
            {instruccionesEfectivo?.referencia && (
              <div className="pago-referencia">
                <p>Código para pagar</p>
                <strong>{instruccionesEfectivo.referencia}</strong>
              </div>
            )}
            {instruccionesEfectivo?.vencimiento && (
              <p className="pago-vencimiento">
                Válido hasta {formatearFechaHora12(instruccionesEfectivo.vencimiento)}
              </p>
            )}
            {instruccionesEfectivo?.url && (
              <a className="pago-accion" href={instruccionesEfectivo.url} target="_blank" rel="noopener noreferrer">
                <ExternalLink aria-hidden="true" /> Ver instrucciones de pago
              </a>
            )}
            <Button
              variant="outline"
              className="pago-accion-secundaria"
              onClick={() => navigate(seguimiento, { state: { pedidoId } })}
            >
              Ir a seguimiento de mi pedido
            </Button>
          </section>
        </div>
      </div>
    );
  }

  if (accionPago !== "PAGAR" && accionPago !== "REINTENTAR") {
    return (
      <div className="pago-pagina">
        <EncabezadoPago titulo="Estado del pago" />
        <div className="pago-ancho pago-estado">
          <Alert variant="info">{accionPago === "CONSULTAR"
            ? "Tu intento está en verificación. Consulta el seguimiento del mismo pedido."
            : "Este pedido ya no admite un nuevo pago en línea."}</Alert>
          <Button type="button" onClick={() => navigate(seguimiento)}>Ver seguimiento</Button>
        </div>
      </div>
    );
  }

  return (
    <div className="pago-pagina pago-pagina--checkout">
      {portada && (
        <img className="pago-portada" src={portada.src} srcSet={portada.srcSet} alt="" />
      )}
      <div className="pago-ancho pago-contenido">
        <EncabezadoPago titulo="Pago de tu pedido" codigo={codigo}
          descripcion="Elige tu método de pago y completa la transacción de forma segura." />
        <AvisoModoPago />
        <div className="pago-grilla">
          <aside className="pago-resumen" aria-labelledby="pago-resumen-titulo">
            <section className="pago-panel">
              <h2 id="pago-resumen-titulo"><ReceiptText aria-hidden="true" /> Tu pedido</h2>
              {items.length > 0 && (
                <ul className="pago-platos">
                  {items.map((item) => (
                    <li key={item.id}>
                      <span className="pago-plato-cantidad">{item.cantidad}x</span>
                      <span className="pago-plato-nombre">{item.nombre_producto}</span>
                      {item.subtotal != null && <span className="pago-plato-subtotal">{formatearPrecio(item.subtotal)}</span>}
                    </li>
                  ))}
                </ul>
              )}
              <div className="pago-total">
                <p>Total a pagar</p>
                <p data-total-pago>
                  {formatearPrecio(total)}
                </p>
              </div>
              <p className="pago-seguridad">
                <ShieldCheck aria-hidden="true" />
                Pago seguro procesado por Mercado Pago. Nunca guardamos los datos de tu tarjeta.
              </p>
              <div className="pago-proveedor">
                <img src="/brand/pagos/mercado-pago.svg" alt="" />
                <strong>Mercado Pago</strong>
              </div>
            </section>
          </aside>

          <div className="pago-metodos-columna">
            <section aria-labelledby="metodo-title" className="pago-panel">
              <h2 id="metodo-title"><CreditCard aria-hidden="true" /> Elige cómo pagar</h2>
              <div ref={metodosRef} className="pago-metodos">
                {METODOS.map(({ value, label, descripcion, icono: Icono }) => {
                  const elegido = metodo === value;
                  return (
                    <button
                      key={value}
                      type="button"
                      aria-pressed={elegido}
                      onClick={() => cambiarMetodo(value)}
                      className="pago-metodo"
                    >
                      <span className="pago-metodo-icono">
                        {value === "YAPE" ? <img src="/brand/pagos/yape.png" alt="" /> : <Icono aria-hidden="true" />}
                      </span>
                      <span className="pago-metodo-texto">
                        <strong>{label}</strong>
                        {value === "TARJETA" && (
                          <span className="pago-marcas-tarjeta">
                            {LOGOS_TARJETAS.map(({ nombre, archivo }) => (
                              <img key={nombre} src={"/brand/pagos/" + archivo} alt={nombre} />
                            ))}
                          </span>
                        )}
                        <small>{descripcion}</small>
                      </span>
                      {elegido && <Check className="pago-metodo-marca" aria-hidden="true" />}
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

            <Card className="pago-panel pago-formulario">
              <CardContent className="pago-formulario-cuerpo">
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

                <div className="pago-brick" hidden={metodo !== "TARJETA"}>
                  {tarjetaFallo ? (
                    <div className="space-y-3 text-center" data-tarjeta-fallo>
                      <TriangleAlert className="mx-auto h-9 w-9 text-brand-warning" aria-hidden="true" />
                      <p className="font-display text-xl font-extrabold text-brand-ink">No pudimos cargar el formulario de tarjeta</p>
                      <p className="text-base text-brand-muted" role={limiteMp ? "alert" : undefined}>
                        {limiteMp ? `${MENSAJE_LIMITE_MP}, o paga con Yape.` : "Revisa tu conexión y vuelve a intentarlo, o paga con Yape."}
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
                  <form onSubmit={handleSubmitYape} noValidate className="pago-yape">
                    <div className="pago-yape-intro">
                      <Smartphone aria-hidden="true" />
                      <div>
                        <strong>Paga con Yape</strong>
                        <p>Abre tu app de Yape, genera un código de aprobación y complétalo acá.</p>
                      </div>
                    </div>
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
                    <div className="pago-yape-campos">
                      <FormField label="Número de celular" required error={erroresYape.telefono}>
                        <InputCelular value={telefono} onChange={(e) => setTelefono(e.target.value)} required className={CAMPO} />
                      </FormField>
                      <FormField label="Código de aprobación (OTP)" required error={erroresYape.otp}>
                        <InputDigitos maximo={6} placeholder="123456" value={otp} onChange={(e) => setOtp(e.target.value)} required className={CAMPO} />
                      </FormField>
                    </div>
                    <Button type="submit" variant="orange" className="pago-accion" disabled={!mp || procesandoYape}>
                      {procesandoYape ? <Spinner size="sm" /> : "Pagar con Yape"}
                    </Button>
                  </form>
                )}

              </CardContent>
            </Card>

            <p className="pago-seguridad pago-seguridad-pie">
              <Lock aria-hidden="true" />
              Conexión segura · tus datos viajan cifrados
            </p>
            {FALTA_CLAVE_EN_DESARROLLO && !tarjetaFallo && (
              <p className="text-center text-xs text-brand-muted">Desarrollo: falta VITE_MP_PUBLIC_KEY en frontend/.env.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
