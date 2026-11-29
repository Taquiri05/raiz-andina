import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, BellRing, Clock, ConciergeBell, Grid2X2, Home, LayoutDashboard, LogOut, MapPin, NotebookPen, Radio, Receipt, Users, WifiOff } from "lucide-react";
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
import "./mozo.css";

const FILTROS_MESA = [
  { id: "todas", texto: "Todas", icono: Grid2X2 },
  { id: "libres", texto: "Libres", icono: MesaIcono },
  { id: "ocupadas", texto: "Ocupadas", icono: MesaIcono },
  { id: "listas", texto: "Listas", icono: ConciergeBell },
];

function MesaIcono({ className }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" className={className} aria-hidden="true">
      <ellipse cx="12" cy="7" rx="10" ry="4" />
      <path d="M3 9v10m18-10v10m-9-8v10" />
    </svg>
  );
}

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
  const [filtro, setFiltro] = useState("todas");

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
  const mesasVisibles = ordenadas.filter((mesa) => {
    if (filtro === "libres") return mesa.estado === "LIBRE";
    if (filtro === "ocupadas") return mesa.estado === "OCUPADA";
    if (filtro === "listas") return mesasConListo.has(mesa.id);
    return true;
  });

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
    <div className="mozo" data-pantalla="mozo">
      <header className="mozo-header">
        <div className="mozo-header__interior">
          <Link to="/" className="mozo-marca">
            <img src="/brand/logo-58.png" srcSet="/brand/logo-58.png 1x, /brand/logo-116.png 2x" width="58" height="58" alt="" />
            <span className="mozo-marca__texto">
              <span className="mozo-marca__nombre font-display">Raíz Andina</span>
              <span className="mozo-marca__subtitulo">Cocina ayacuchana</span>
            </span>
          </Link>
          <nav className="mozo-header__acciones" aria-label="Navegación del mozo">
            <Link to="/" className="mozo-enlace">
              <Home className="h-5 w-5" aria-hidden="true" /> Inicio
            </Link>
            <span className="mozo-header__sede">
              <MapPin className="h-5 w-5" aria-hidden="true" /> {sede?.nombre ?? "Tu sede"}
            </span>
            <Link to="/mozo" className="mozo-enlace" aria-current="page">
              <LayoutDashboard className="h-5 w-5" aria-hidden="true" /> Panel
            </Link>
            <span className="mozo-header__usuario">{formatearNombre(usuario?.nombre)}</span>
            <Button variant="ghost" className="mozo-enlace" onClick={salir}>
              <LogOut className="h-5 w-5" aria-hidden="true" /> Salir
            </Button>
          </nav>
        </div>
      </header>

      <main className="mozo-ancho mozo-main">
        <div className="mozo-encabezado">
          <h1 className="font-display"><ConciergeBell aria-hidden="true" /> Salón</h1>
          <span className="mozo-conexion" data-conectado={conectado} role="status">
            {conectado ? <Radio className="h-4 w-4" aria-hidden="true" /> : <WifiOff className="h-4 w-4" aria-hidden="true" />}
            {conectado ? "En vivo" : "Reconectando…"}
          </span>
        </div>
        {cobro && cobro.pedidos.length > 0 && (
          <Alert variant="success" data-cobro-registrado>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span>
                <strong>Cuenta de la mesa {cobro.mesa} cerrada.</strong> Comprobante de pago:
              </span>
              <span className="flex flex-wrap gap-2">
                {cobro.pedidos.map((pedido) => (
                  <Button key={pedido.id} size="sm" variant="outline" className="mozo-secundario" onClick={() => descargarComprobante(pedido)}>
                    <Receipt className="h-4 w-4" aria-hidden="true" /> Comprobante {pedido.codigo}
                  </Button>
                ))}
                <Button size="sm" variant="ghost" className="mozo-secundario" onClick={() => { setCobro(null); setErrorComprobante(""); }}>Cerrar</Button>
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
              <span className="flex flex-wrap gap-2">
                <Button size="sm" variant="orange" className="mozo-primario" onClick={() => { setMesaId(aviso.mesa_id); descartarAviso(aviso.pedido_id); }}>
                  Ver mesa
                </Button>
                <Button size="sm" variant="ghost" className="mozo-secundario" onClick={() => descartarAviso(aviso.pedido_id)}>Cerrar</Button>
              </span>
            </div>
          </Alert>
        ))}

        {error && (
          <Alert variant="error">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span>{error}</span>
              <Button size="sm" variant="outline" className="mozo-secundario" onClick={recargar}>Reintentar</Button>
            </div>
          </Alert>
        )}

        <ul className="mozo-resumen" aria-label="Resumen del salón" data-resumen-salon>
          {[
            { id: "libres", etiqueta: "Libres", valor: conteo.libres, icono: MesaIcono },
            { id: "ocupadas", etiqueta: "Ocupadas", valor: conteo.ocupadas, icono: MesaIcono },
            { id: "listas", etiqueta: "Pedido listo", valor: conteo.listos, icono: ConciergeBell },
          ].map(({ id, etiqueta, valor, icono: Icono }) => (
            <li key={id} className="mozo-indicador" data-filtro={id}>
              <span className="mozo-indicador__icono"><Icono className="h-7 w-7 sm:h-9 sm:w-9" aria-hidden="true" /></span>
              <div>
                <p className="font-display tabular-nums">{valor}</p>
                <p>{etiqueta}</p>
              </div>
            </li>
          ))}
        </ul>

        <div className="mozo-filtros" role="group" aria-labelledby="mozo-filtros-titulo">
          <p id="mozo-filtros-titulo">Filtrar mesas</p>
          <div className="mozo-filtros__botones">
            {FILTROS_MESA.map(({ id, texto, icono: Icono }) => (
              <button key={id} type="button" data-filtro={id} aria-pressed={filtro === id} onClick={() => setFiltro(id)}>
                <Icono className="h-5 w-5" aria-hidden="true" /> {texto}
              </button>
            ))}
          </div>
        </div>

        {cargando ? (
          <LoadingPage message="Cargando las mesas…" />
        ) : ordenadas.length === 0 && !error ? (
          <EmptyState icon={MesaIcono} title="Tu sede no tiene mesas activas" description="Pídele al administrador de la sede que registre las mesas." />
        ) : mesasVisibles.length === 0 ? (
          !error && <EmptyState icon={MesaIcono} title="Sin mesas para este filtro" description="Selecciona Todas para volver a ver el salón." />
        ) : (
          <ul className="mozo-mesas" aria-label="Mesas de la sede">
            {mesasVisibles.map((mesa) => {
              const estado = ESTADO_MESA[mesa.estado] || ESTADO_MESA.LIBRE;
              const mia = mesa.cuenta && mesa.cuenta.mozo_id === usuario?.id;
              const listo = mesasConListo.has(mesa.id);
              const apertura = mesa.cuenta ? aperturaCuenta(mesa.cuenta.abierta_at) : null;
              const tomarPedido = mesa.estado === "LIBRE" && !mesa.cuenta;
              const accion = tomarPedido ? "Tomar pedido" : mesa.cuenta ? "Ver pedido" : "Ver mesa";
              const IconoAccion = tomarPedido ? NotebookPen : Receipt;
              return (
                <li key={mesa.id}>
                  <button
                    type="button"
                    data-mesa={mesa.numero}
                    data-estado={mesa.estado}
                    onClick={() => setMesaId(mesa.id)}
                    className="mozo-mesa"
                    data-lista={listo}
                  >
                    <span className="mozo-mesa__cabecera">
                      <span className="mozo-mesa__titulo font-display">
                        <MesaIcono className="h-8 w-8 shrink-0" /> Mesa {mesa.numero}
                      </span>
                      <Badge variant={estado.variante} className="mozo-mesa__estado">{estado.etiqueta}</Badge>
                    </span>
                    <span className="mozo-mesa__datos">
                      <span className="flex items-center gap-1.5 font-medium">
                        <Users className="h-5 w-5" aria-hidden="true" /> {mesa.capacidad} {mesa.capacidad === 1 ? "persona" : "personas"}
                      </span>
                      {mesa.cuenta && (
                        <>
                          <span className="flex flex-wrap items-center gap-1.5 font-bold">
                            <Receipt className="h-5 w-5" aria-hidden="true" /> {mia ? "Tu cuenta" : "Otro mozo"}: <strong className="tabular-nums text-brand-orange">{formatearPrecio(mesa.cuenta.total)}</strong>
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
                      <span className="mozo-mesa__lista" data-pedido-listo-mesa>
                        <BellRing className="h-5 w-5" aria-hidden="true" /> Pedido listo
                      </span>
                    )}
                    <span className={cn("mozo-mesa__accion", tomarPedido && "mozo-mesa__accion--libre")}>
                      <IconoAccion className="h-5 w-5" aria-hidden="true" />
                      {accion}
                      <ArrowRight className="h-5 w-5" aria-hidden="true" />
                    </span>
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
