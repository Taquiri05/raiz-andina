import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Armchair, BellRing, Clock, Home, LogOut, MapPin, Radio, Users, WifiOff } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { authService } from "@/services/authService";
import { sedeService } from "@/services/sedeService";
import { useSalon } from "@/hooks/useSalon";
import { formatearPrecio } from "@/utils/formatters";
import { formatearHora12 } from "@/utils/fechaHora";
import { aperturaCuenta } from "@/utils/aperturaCuenta";
import { avisosVigentes, mesasConPedidoListo } from "@/utils/avisosSalon";
import { formatearNombre } from "@/utils/nombres";
import { Modal } from "@/components/admin/AdminCards";
import { comprobanteService } from "@/services/comprobanteService";
import { MesaPanel } from "@/components/mozo/MesaPanel";
import { ESTADO_MESA } from "@/components/mozo/etiquetas";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { cn } from "@/lib/utils";

/**
 * /mozo — Panel del Mozo (ADR-13, HU-53 a HU-56): mesas de su sede en tiempo
 * real, apertura de cuenta, pedidos por rondas, entrega y cobro presencial.
 * Pensado para usarse de pie con el celular o la tablet: tarjetas grandes y una sola columna a 360 px.
 */
export default function MozoPage() {
  const navigate = useNavigate();
  const { usuario, refreshToken, logout } = useAuthStore();
  const { mesas, cuentas, cargando, error, conectado, avisos, descartarAviso, recargar } = useSalon(usuario?.sede_id);
  const [mesaId, setMesaId] = useState(null);
  const [cobro, setCobro] = useState(null);
  const [errorComprobante, setErrorComprobante] = useState("");
  const [sede, setSede] = useState(null);

  // El nombre de la sede sale de la lista pública de sedes (la sesión solo trae su id).
  useEffect(() => {
    if (!usuario?.sede_id) return undefined;
    let vigente = true;
    sedeService
      .listar()
      .then((sedes) => vigente && setSede(sedes.find((s) => s.id === usuario.sede_id) || null))
      .catch(() => {});
    return () => {
      vigente = false;
    };
  }, [usuario?.sede_id]);

  const ordenadas = useMemo(() => [...mesas].sort((a, b) => a.numero - b.numero), [mesas]);
  const mesaActual = mesas.find((m) => m.id === mesaId) || null;
  // Un aviso solo vive mientras el pedido siga «Listo» en una mesa con cuenta abierta (al entregar, cancelar o cerrar la cuenta se va).
  const misAvisos = useMemo(() => avisosVigentes(avisos.filter((a) => a.mozo_id === usuario?.id), mesas, cuentas), [avisos, usuario?.id, mesas, cuentas]);
  const numeroDeMesa = (id) => mesas.find((m) => m.id === id)?.numero;

  // Mesas con algún pedido «Listo» por llevar: por la cuenta abierta o por el aviso en vivo de cocina (RF-NOT-07).
  const mesasConListo = useMemo(() => mesasConPedidoListo(misAvisos, mesas, cuentas), [misAvisos, mesas, cuentas]);

  const conteo = useMemo(
    () => ({
      libres: mesas.filter((m) => m.estado === "LIBRE").length,
      ocupadas: mesas.filter((m) => m.estado === "OCUPADA").length,
      listos: mesasConListo.size,
    }),
    [mesas, mesasConListo]
  );

  const descargarComprobante = async (pedido) => {
    setErrorComprobante("");
    try {
      const blob = await comprobanteService.descargarPdf(pedido.id);
      const url = URL.createObjectURL(blob);
      const enlace = document.createElement("a");
      enlace.href = url;
      enlace.download = `comprobante-${pedido.codigo}.pdf`;
      document.body.appendChild(enlace);
      enlace.click();
      enlace.remove();
      URL.revokeObjectURL(url);
    } catch {
      setErrorComprobante("No se pudo descargar el comprobante. Inténtalo de nuevo.");
    }
  };

  const salir = async () => {
    try {
      await authService.logout(refreshToken);
    } catch {
      /* el token ya no sirve: igual se cierra la sesión local */
    }
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-brand-cream" data-pantalla="mozo">
      <header className="border-b border-brand-line bg-brand-surface shadow-card">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-3 px-4 py-3 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <img src="/brand/logo-58.png" srcSet="/brand/logo-58.png 1x, /brand/logo-116.png 2x" width="48" height="48" alt="Raíz Andina" className="h-12 w-12 shrink-0 rounded-full" />
            <div className="min-w-0">
              <h1 className="font-display text-3xl font-extrabold leading-tight text-brand-ink">Salón</h1>
              <p className="text-base text-brand-muted">
                <strong className="text-brand-ink">{formatearNombre(usuario?.nombre)}</strong>
                <span className="mx-1.5" aria-hidden="true">·</span>
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-4 w-4" aria-hidden="true" />
                  {sede?.nombre ?? "Tu sede"}
                </span>
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={cn(
                "inline-flex min-h-11 items-center gap-2 rounded-full border-2 px-4 text-base font-bold",
                conectado ? "border-brand-success bg-brand-surface text-brand-ink" : "border-brand-error bg-brand-surface text-brand-error"
              )}
            >
              {conectado ? <Radio className="h-4 w-4 text-brand-success" aria-hidden="true" /> : <WifiOff className="h-4 w-4" aria-hidden="true" />}
              {conectado ? "En vivo" : "Reconectando…"}
            </span>
            <Button variant="ghost" className="min-h-11 text-base font-semibold" onClick={() => navigate("/")}>
              <Home className="h-5 w-5" aria-hidden="true" /> Inicio
            </Button>
            <Button variant="outline" className="min-h-11 border-2 text-base font-bold" onClick={salir}>
              <LogOut className="h-5 w-5" aria-hidden="true" /> Salir
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl space-y-5 px-4 py-5 sm:px-6 sm:py-6">
        {cobro && cobro.pedidos.length > 0 && (
          <Alert variant="success" data-cobro-registrado>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span>
                <strong>Cuenta de la mesa {cobro.mesa} cerrada.</strong> Comprobante de pago:
              </span>
              <span className="flex flex-wrap gap-2">
                {cobro.pedidos.map((pedido) => (
                  <Button key={pedido.id} size="sm" variant="outline" className="min-h-11" onClick={() => descargarComprobante(pedido)}>
                    Comprobante {pedido.codigo}
                  </Button>
                ))}
                <Button size="sm" variant="ghost" className="min-h-11" onClick={() => { setCobro(null); setErrorComprobante(""); }}>Cerrar</Button>
              </span>
            </div>
            {errorComprobante && <p role="alert" className="mt-2 text-base">{errorComprobante}</p>}
          </Alert>
        )}

        {misAvisos.map((aviso) => (
          <Alert key={aviso.pedido_id} variant="warning" data-aviso-listo={aviso.codigo}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span>
                <strong>Pedido listo:</strong> {aviso.codigo}
                {numeroDeMesa(aviso.mesa_id) ? ` de la mesa ${numeroDeMesa(aviso.mesa_id)}` : ""} está listo para llevar.
              </span>
              <span className="flex gap-2">
                <Button size="sm" variant="orange" className="min-h-11" onClick={() => { setMesaId(aviso.mesa_id); descartarAviso(aviso.pedido_id); }}>
                  Ver mesa
                </Button>
                <Button size="sm" variant="ghost" className="min-h-11" onClick={() => descartarAviso(aviso.pedido_id)}>Cerrar</Button>
              </span>
            </div>
          </Alert>
        ))}

        {error && (
          <Alert variant="error">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span>{error}</span>
              <Button size="sm" variant="outline" className="min-h-11" onClick={recargar}>Reintentar</Button>
            </div>
          </Alert>
        )}

        <ul className="grid grid-cols-3 gap-3" aria-label="Resumen del salón" data-resumen-salon>
          {[
            { etiqueta: "Libres", valor: conteo.libres, punto: "bg-brand-success" },
            { etiqueta: "Ocupadas", valor: conteo.ocupadas, punto: "bg-brand-error" },
            { etiqueta: "Pedido listo", valor: conteo.listos, punto: "bg-brand-gold" },
          ].map(({ etiqueta, valor, punto }) => (
            <li key={etiqueta} className="rounded-xl border border-brand-line bg-brand-surface p-3 shadow-card sm:p-4">
              <p className="font-display text-3xl font-extrabold tabular-nums text-brand-ink">{valor}</p>
              <p className="flex items-center gap-2 text-base font-semibold text-brand-muted">
                <span className={cn("h-3 w-3 shrink-0 rounded-full", punto)} aria-hidden="true" />
                {etiqueta}
              </p>
            </li>
          ))}
        </ul>

        {cargando ? (
          <LoadingPage message="Cargando las mesas…" />
        ) : ordenadas.length === 0 && !error ? (
          <EmptyState icon={Armchair} title="Tu sede no tiene mesas activas" description="Pídele al administrador de la sede que registre las mesas." />
        ) : (
          <ul className="grid grid-cols-1 gap-4 min-[480px]:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" aria-label="Mesas de la sede">
            {ordenadas.map((mesa) => {
              const estado = ESTADO_MESA[mesa.estado] || ESTADO_MESA.LIBRE;
              const mia = mesa.cuenta && mesa.cuenta.mozo_id === usuario?.id;
              const listo = mesasConListo.has(mesa.id);
              const apertura = mesa.cuenta ? aperturaCuenta(mesa.cuenta.abierta_at) : null;
              return (
                <li key={mesa.id}>
                  <button
                    type="button"
                    data-mesa={mesa.numero}
                    data-estado={mesa.estado}
                    onClick={() => setMesaId(mesa.id)}
                    className={cn(
                      "flex min-h-36 w-full flex-col gap-3 rounded-xl border border-brand-line bg-brand-surface p-4 text-left shadow-card transition duration-150 ease-out hover:border-brand-brick hover:shadow-elevated active:scale-[0.98] focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold sm:p-5",
                      listo && "ring-2 ring-brand-gold"
                    )}
                  >
                    <span className="flex items-start justify-between gap-2">
                      <span className="font-display text-3xl font-extrabold text-brand-ink">Mesa {mesa.numero}</span>
                      <Badge variant={estado.variante} className="px-3 py-1.5 text-base">{estado.etiqueta}</Badge>
                    </span>
                    <span className="flex flex-col gap-1.5 text-base text-brand-muted">
                      <span className="flex items-center gap-1.5 font-medium">
                        <Users className="h-5 w-5" aria-hidden="true" /> {mesa.capacidad} {mesa.capacidad === 1 ? "persona" : "personas"}
                      </span>
                      {mesa.cuenta && (
                        <>
                          <span className="font-bold text-brand-ink">
                            {mia ? "Tu cuenta" : "Otro mozo"}: <span className="font-display text-xl tabular-nums text-brand-orange">{formatearPrecio(mesa.cuenta.total)}</span>
                          </span>
                          {apertura && (
                            <span className="flex items-center gap-1.5 text-sm font-medium">
                              <Clock className="h-4 w-4" aria-hidden="true" /> Abierta a las {apertura.hora}{apertura.hace ? " · " + apertura.hace : ""}
                            </span>
                          )}
                        </>
                      )}
                      {!mesa.cuenta && mesa.reserva_proxima && <span className="font-medium">Reserva a las {formatearHora12(mesa.reserva_proxima.hora)}</span>}
                    </span>
                    {listo && (
                      <span className="mt-auto inline-flex items-center gap-2 rounded-lg bg-brand-gold px-3 py-2 text-base font-extrabold text-brand-ink" data-pedido-listo-mesa>
                        <BellRing className="h-5 w-5" aria-hidden="true" /> Pedido listo
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </main>

      <Modal open={Boolean(mesaActual)} onClose={() => setMesaId(null)} title={mesaActual ? `Mesa ${mesaActual.numero}` : "Mesa"} ancho="max-w-2xl">
        {mesaActual && (
          <MesaPanel
            key={mesaActual.id}
            mesa={mesaActual}
            usuario={usuario}
            onCambio={(cerrar, cierre) => {
              recargar();
              if (cierre) {
                // Cuenta cerrada: ningún aviso de esa mesa debe quedar en pantalla.
                avisos.filter((a) => a.mesa_id === mesaActual.id).forEach((a) => descartarAviso(a.pedido_id));
                setCobro(cierre);
              }
              if (cerrar) setMesaId(null);
            }}
          />
        )}
      </Modal>
    </div>
  );
}
