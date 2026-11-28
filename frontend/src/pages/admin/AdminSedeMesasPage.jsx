import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Armchair, CalendarDays, CheckCircle2, ClipboardList, Clock, ConciergeBell, Grid2X2, List, Map, Pencil, Plus, Power, Search, Users } from "lucide-react";
import { Link, useOutletContext } from "react-router-dom";
import { salonService } from "@/services/salonService";
import { mesaService } from "@/services/mesaService";
import { getErrorMessage } from "@/services/api";
import { useSalon } from "@/hooks/useSalon";
import { formatearPrecio } from "@/utils/formatters";
import { aperturaCuenta } from "@/utils/aperturaCuenta";
import { ESTADO_MESA, etiquetaPedido } from "@/components/mozo/etiquetas";
import { AgendaReservas } from "@/components/admin/AgendaReservas";
import { FormularioMesa } from "@/components/admin/FormularioMesa";
import { Modal } from "@/components/admin/AdminCards";
import { textoTipoMesa } from "@/utils/resumenReserva";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { cn } from "@/lib/utils";
import "./sede-mesas-alertas.css";
import "./sede-plano-salon.css";

const VISTAS = [
  { id: "salon", etiqueta: "Salón", icono: Armchair },
  { id: "reservas", etiqueta: "Reservas", icono: ConciergeBell },
];

const ESTADOS_SALON = [
  { estado: "LIBRE", etiqueta: "Libres", Icono: CheckCircle2 },
  { estado: "OCUPADA", etiqueta: "Ocupadas", Icono: Users },
  { estado: "RESERVADA", etiqueta: "Reservadas", Icono: CalendarDays },
];

function DibujoMesa({ capacidad }) {
  const rectangular = capacidad > 4;
  return (
    <svg className="sede-mesa-dibujo" viewBox="0 0 120 96" aria-hidden="true" focusable="false">
      <g className="sede-mesa-sillas">
        {rectangular ? (
          <>
            <rect x="30" y="4" width="24" height="19" rx="6" /><rect x="66" y="4" width="24" height="19" rx="6" />
            <rect x="30" y="73" width="24" height="19" rx="6" /><rect x="66" y="73" width="24" height="19" rx="6" />
            <rect x="7" y="36" width="19" height="24" rx="6" /><rect x="94" y="36" width="19" height="24" rx="6" />
          </>
        ) : (
          <>
            <rect x="49" y="4" width="22" height="22" rx="6" /><rect x="49" y="70" width="22" height="22" rx="6" />
            {capacidad > 2 && <><rect x="15" y="37" width="23" height="22" rx="6" /><rect x="82" y="37" width="23" height="22" rx="6" /></>}
          </>
        )}
      </g>
      {rectangular
        ? <rect className="sede-mesa-tablero" x="19" y="18" width="82" height="60" rx="12" />
        : <circle className="sede-mesa-tablero" cx="60" cy="48" r="31" />}
    </svg>
  );
}

function PlantaDelSalon() {
  return (
    <svg className="sede-plano-planta" viewBox="0 0 40 47" aria-hidden="true">
      <path d="M18 33Q7 26 6 15q11 1 14 12Q10 12 20 3q6 7 2 23 4-13 14-14-2 15-13 21" fill="#687a3c" stroke="#4d5f2f" strokeWidth="1.2" />
      <path d="M12 33h17l-3 11H15z" fill="#b77746" stroke="#835232" strokeWidth="1.2" />
      <path d="M11 33h19v4H11z" fill="#d59562" />
    </svg>
  );
}

/**
 * /admin/sede/mesas — Salón de la sede para el Administrador (RF-MES-01/10/12, HU-39), dividido en dos vistas:
 * «Salón» (mesas y cuentas abiertas) y «Reservas» (agenda de cualquier día con Asistió / No se presentó).
 */
export default function AdminSedeMesasPage() {
  const { sedeId, esSuperAdmin } = useOutletContext();
  const salon = useSalon(esSuperAdmin ? null : sedeId);
  const [vista, setVista] = useState("salon");
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");
  const [exito, setExito] = useState("");
  const [procesando, setProcesando] = useState(false);
  // Gestión de mesas: lista completa (con las desactivadas), formulario de alta o edición y confirmación de desactivar.
  const [mesasAdmin, setMesasAdmin] = useState([]);
  const [formulario, setFormulario] = useState(null); // { mesa } o null
  const [aDesactivar, setADesactivar] = useState(null);
  const [errorDesactivar, setErrorDesactivar] = useState("");
  const [filtroEstado, setFiltroEstado] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [presentacion, setPresentacion] = useState("salon");
  const [mesaId, setMesaId] = useState(null);
  const detalleRef = useRef(null);

  const cargarMesasAdmin = useCallback(async () => {
    if (esSuperAdmin) return;
    try {
      setMesasAdmin(await mesaService.listar({ todas: 1 }));
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }, [esSuperAdmin]);

  useEffect(() => {
    cargarMesasAdmin();
  }, [cargarMesasAdmin]);

  const tipoDe = (id) => mesasAdmin.find((m) => m.id === id);
  const inactivas = useMemo(() => mesasAdmin.filter((m) => !m.activo).sort((a, b) => a.numero - b.numero), [mesasAdmin]);

  const mesas = useMemo(() => [...salon.mesas].sort((a, b) => a.numero - b.numero), [salon.mesas]);
  const cuentas = useMemo(
    () => [...salon.cuentas].sort((a, b) => String(a.abierta_at || "").localeCompare(String(b.abierta_at || "")) || a.id - b.id),
    [salon.cuentas]
  );
  const conteo = useMemo(() => {
    const total = { LIBRE: 0, OCUPADA: 0, RESERVADA: 0 };
    mesas.forEach((m) => {
      if (total[m.estado] !== undefined) total[m.estado] += 1;
    });
    return total;
  }, [mesas]);
  const visibles = mesas.filter((mesa) =>
    (!filtroEstado || mesa.estado === filtroEstado) && String(mesa.numero).includes(busqueda.trim())
  );
  const seleccionada = visibles.find((mesa) => mesa.id === mesaId) || visibles[0];
  const estadoSeleccionado = seleccionada && (ESTADO_MESA[seleccionada.estado] || ESTADO_MESA.LIBRE);
  const cuentaSeleccionada = seleccionada?.cuenta && cuentas.find((cuenta) => cuenta.id === seleccionada.cuenta.id);
  const inicio = seleccionada?.cuenta && aperturaCuenta(seleccionada.cuenta.abierta_at);

  const elegirMesa = (id) => {
    setMesaId(id);
    if (window.matchMedia("(max-width: 71.99rem)").matches) {
      detalleRef.current?.focus({ preventScroll: true });
      detalleRef.current?.scrollIntoView({ block: "start" });
    }
  };

  if (esSuperAdmin) {
    return (
      <Alert variant="info">
        El salón lo opera el administrador de cada sede. Entra con una cuenta de Administrador de Sede para ver las mesas.
      </Alert>
    );
  }

  const ejecutar = async (accion, mensaje) => {
    setProcesando(true);
    setError("");
    setExito("");
    try {
      await accion();
      setExito(mensaje);
      await Promise.all([salon.recargar(), cargarMesasAdmin()]);
      setVersion((v) => v + 1);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setProcesando(false);
    }
  };

  const guardada = async (mensaje) => {
    setFormulario(null);
    setError("");
    setExito(mensaje);
    await Promise.all([salon.recargar(), cargarMesasAdmin()]);
  };

  const desactivar = async () => {
    setProcesando(true);
    setErrorDesactivar("");
    try {
      await mesaService.cambiarEstado(aDesactivar.id, false);
      const numero = aDesactivar.numero;
      setADesactivar(null);
      setError("");
      setExito(`Mesa ${numero} desactivada: ya no se ofrece en reservas nuevas.`);
      await Promise.all([salon.recargar(), cargarMesasAdmin()]);
    } catch (err) {
      setErrorDesactivar(getErrorMessage(err));
    } finally {
      setProcesando(false);
    }
  };

  return (
    <div className="sede-operativa" data-pantalla="mesas-sede">
      <header className="sede-plano-cabecera">
        <div>
          <h1><Armchair aria-hidden="true" /> Mesas de la sede</h1>
          <p>Gestiona las mesas, la ocupación y las reservas de tu sede.</p>
        </div>
        <div role="tablist" aria-label="Vistas de la pestaña Mesas" className="sede-plano-pestanas">
          {VISTAS.map(({ id, etiqueta, icono: Icono }) => (
            <button
              key={id}
              type="button"
              role="tab"
              id={"vista-" + id}
              aria-selected={vista === id}
              aria-controls={"panel-" + id}
              onClick={() => setVista(id)}
              className={cn(
                "flex min-h-12 flex-1 items-center justify-center gap-2 rounded-lg text-base font-bold transition-colors focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold sm:flex-none",
                vista === id ? "bg-brand-brick text-brand-surface" : "text-brand-ink hover:bg-brand-cream"
              )}
            >
              <Icono className="h-5 w-5" aria-hidden="true" />
              {etiqueta}
            </button>
          ))}
        </div>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {exito && <Alert variant="success">{exito}</Alert>}
      {salon.error && (
        <Alert variant="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{salon.error}</span>
            <Button size="sm" variant="outline" className="min-h-11" onClick={salon.recargar}>Reintentar</Button>
          </div>
        </Alert>
      )}

      {vista === "salon" && (
        <div role="tabpanel" id="panel-salon" aria-labelledby="vista-salon" className="sede-operativa">
          {!salon.cargando && !salon.error && (
            <ul className="sede-operativa-resumen" aria-label="Resumen de mesas" data-resumen-mesas>
              {[{ estado: "", etiqueta: "Mesas activas", Icono: Armchair }, ...ESTADOS_SALON].map(({ estado, etiqueta, Icono }) => (
                <li key={etiqueta} data-estado={estado}>
                  <span className="sede-operativa-icono"><Icono aria-hidden="true" /></span>
                  <div><span>{etiqueta}</span><strong>{estado ? conteo[estado] : mesas.length}</strong></div>
                </li>
              ))}
            </ul>
          )}

          <section aria-labelledby="mesas-titulo" className="space-y-4">
            <div className="sede-operativa-filtros">
              <label className="sede-productos-busqueda">
                <Search aria-hidden="true" /><span className="sr-only">Buscar mesa por número</span>
                <input type="search" placeholder="Buscar mesa por número…" value={busqueda} onChange={(evento) => setBusqueda(evento.target.value)} />
              </label>
              <Select aria-label="Filtrar mesas por estado" value={filtroEstado} onChange={(evento) => setFiltroEstado(evento.target.value)}>
                <option value="">Todos los estados</option>
                {ESTADOS_SALON.map(({ estado, etiqueta }) => <option key={estado} value={estado}>{etiqueta}</option>)}
              </Select>
              <Button variant="orange" className="min-h-11" onClick={() => setFormulario({ mesa: null })}>
                <Plus aria-hidden="true" /> Agregar mesa
              </Button>
            </div>
            <div className="sede-mesas-distribucion">
              <div className="sede-operativa-panel">
                <div className="sede-operativa-cabecera">
                  <h3 id="mesas-titulo"><Map aria-hidden="true" /> Plano del salón</h3>
                  <div className="sede-mesas-vistas" role="group" aria-label="Presentación de mesas">
                    <button type="button" aria-pressed={presentacion === "salon"} onClick={() => setPresentacion("salon")}><Grid2X2 aria-hidden="true" /> Vista de mesas</button>
                    <button type="button" aria-pressed={presentacion === "lista"} onClick={() => setPresentacion("lista")}><List aria-hidden="true" /> Lista</button>
                  </div>
                </div>
                {salon.cargando ? (
                  <LoadingPage message="Cargando las mesas…" />
                ) : mesas.length === 0 && !salon.error ? (
                  <EmptyState icon={Armchair} title="Sin mesas activas" description="Registra las mesas de la sede para empezar a atender en salón." />
                ) : visibles.length === 0 ? (
                  <p role="status" className="sede-operativa-vacio">No hay mesas que coincidan con los filtros.</p>
                ) : (
                  <div className="sede-plano-superficie">
                    {presentacion === "salon" && <><PlantaDelSalon /><PlantaDelSalon /></>}
                    <ul className="sede-mesas-lista" data-presentacion={presentacion} data-grupo-corto={visibles.length <= 4}>
                      {visibles.map((mesa) => {
                        const estado = ESTADO_MESA[mesa.estado] || ESTADO_MESA.LIBRE;
                        return (
                          <li key={mesa.id} data-mesa-sede={mesa.numero} data-estado={mesa.estado}>
                            <button type="button" className="sede-mesa-select" aria-controls="sede-mesa-detalle" aria-pressed={mesa.id === seleccionada?.id} onClick={() => elegirMesa(mesa.id)}>
                              <span className="sede-mesa-mueble" aria-hidden="true">
                                <DibujoMesa capacidad={mesa.capacidad} />
                                <span>{mesa.numero}</span>
                              </span>
                              <span className="sede-mesa-etiquetas">
                                <strong>Mesa {mesa.numero}</strong>
                                <small>{mesa.capacidad} {mesa.capacidad === 1 ? "persona" : "personas"}</small>
                                <span className="sede-mesa-estado">{estado.etiqueta}</span>
                              </span>
                            </button>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                )}
                {presentacion === "salon" && visibles.length > 0 && (
                  <p className="sede-plano-nota">Distribución ilustrativa por número de mesa.</p>
                )}
                {visibles.some((mesa) => mesa.estado === "OCUPADA" && !mesa.cuenta && mesa.id !== seleccionada?.id) && (
                  <div className="sede-mesa-accesos">
                    {visibles.filter((mesa) => mesa.estado === "OCUPADA" && !mesa.cuenta && mesa.id !== seleccionada?.id).map((mesa) => (
                      <Button key={mesa.id} type="button" variant="outline" size="sm" disabled={procesando}
                        onClick={() => ejecutar(() => salonService.liberarMesa(mesa.id), `Mesa ${mesa.numero} liberada.`)}>
                        Liberar mesa {mesa.numero}
                      </Button>
                    ))}
                  </div>
                )}
              </div>

              <aside id="sede-mesa-detalle" className="sede-operativa-panel sede-mesa-detalle" aria-labelledby="sede-mesa-detalle-titulo" ref={detalleRef} tabIndex={-1}>
                <h3 id="sede-mesa-detalle-titulo"><Armchair aria-hidden="true" /> Detalle de la mesa</h3>
                {seleccionada ? (
                  <>
                    <div className="sede-mesa-detalle-encabezado" data-estado={seleccionada.estado}>
                      <span className="sede-mesa-mueble" aria-hidden="true"><DibujoMesa capacidad={seleccionada.capacidad} /></span>
                      <div><h4>Mesa {seleccionada.numero}</h4><span className="sede-mesa-estado">{estadoSeleccionado.etiqueta}</span></div>
                    </div>
                    <dl className="sede-mesa-datos">
                      <div><dt><Users aria-hidden="true" /> Capacidad</dt><dd>{seleccionada.capacidad} {seleccionada.capacidad === 1 ? "persona" : "personas"}</dd></div>
                      {textoTipoMesa(tipoDe(seleccionada.id)?.tipo_ocasion) && (
                        <div><dt><Armchair aria-hidden="true" /> Tipo de mesa</dt><dd>{textoTipoMesa(tipoDe(seleccionada.id).tipo_ocasion)}</dd></div>
                      )}
                      <div><dt><ClipboardList aria-hidden="true" /> Cuenta</dt><dd>{seleccionada.cuenta ? formatearPrecio(seleccionada.cuenta.total) : "Sin cuenta abierta"}</dd></div>
                      {inicio && <div><dt><Clock aria-hidden="true" /> Apertura</dt><dd>{inicio.hora}{inicio.hace ? " · " + inicio.hace : ""}</dd></div>}
                    </dl>
                    {cuentaSeleccionada?.pedidos?.length > 0 && (
                      <ul className="sede-mesa-pedidos" aria-label="Pedidos asociados">
                        {cuentaSeleccionada.pedidos.map((pedido) => (
                          <li key={pedido.id}>
                            <Link to={`/admin/sede/pedidos?pedido=${pedido.id}`}>Ver pedido {pedido.codigo}</Link>
                          </li>
                        ))}
                      </ul>
                    )}
                    <div className="sede-mesa-accesos">
                      {seleccionada.estado === "OCUPADA" && !seleccionada.cuenta && (
                        <Button type="button" variant="orange" disabled={procesando}
                          onClick={() => ejecutar(() => salonService.liberarMesa(seleccionada.id), `Mesa ${seleccionada.numero} liberada.`)}>
                          Liberar mesa
                        </Button>
                      )}
                      <Button type="button" variant="outline" disabled={procesando || !tipoDe(seleccionada.id)}
                        aria-label={`Editar la mesa ${seleccionada.numero}`} onClick={() => setFormulario({ mesa: tipoDe(seleccionada.id) })}>
                        <Pencil aria-hidden="true" /> Editar
                      </Button>
                      <Button type="button" variant="ghost" disabled={procesando} aria-label={`Desactivar la mesa ${seleccionada.numero}`}
                        onClick={() => { setErrorDesactivar(""); setADesactivar(seleccionada); }}>
                        <Power aria-hidden="true" /> Desactivar
                      </Button>
                    </div>
                  </>
                ) : (
                  <p className="sede-operativa-vacio">Selecciona una mesa para consultar sus datos.</p>
                )}
              </aside>
            </div>
          </section>

          {inactivas.length > 0 && (
            <section aria-labelledby="inactivas-titulo" className="space-y-4" data-mesas-desactivadas>
              <h3 id="inactivas-titulo" className="flex items-center gap-2 font-display text-2xl font-extrabold text-brand-ink">
                <Power className="h-6 w-6 text-brand-muted" aria-hidden="true" /> Mesas desactivadas
              </h3>
              <p className="-mt-2 text-base text-brand-muted">No se ofrecen en reservas nuevas ni se asignan solas. Sus reservas y cuentas anteriores se conservan.</p>
              <ul className="grid gap-4 min-[420px]:grid-cols-2 xl:grid-cols-3">
                {inactivas.map((mesa) => (
                  <li key={mesa.id} data-mesa-inactiva={mesa.numero}>
                    <Card className="h-full min-w-0 border-dashed bg-brand-cream shadow-none">
                      <CardContent className="flex h-full flex-col gap-3 p-5">
                        <div className="flex items-start justify-between gap-3">
                          <h4 className="font-display text-2xl font-extrabold text-brand-muted">Mesa {mesa.numero}</h4>
                          <Badge variant="default" className="px-3 py-1.5 text-base">Desactivada</Badge>
                        </div>
                        <p className="flex items-center gap-2 text-base font-medium text-brand-muted">
                          <Users className="h-5 w-5" aria-hidden="true" />
                          {mesa.capacidad} {mesa.capacidad === 1 ? "persona" : "personas"}
                          {textoTipoMesa(mesa.tipo_ocasion) ? " · " + textoTipoMesa(mesa.tipo_ocasion) : ""}
                        </p>
                        <div className="mt-auto flex flex-wrap gap-2 border-t border-brand-line pt-3">
                          <Button size="sm" variant="orange" className="min-h-11 flex-1" disabled={procesando}
                            aria-label={`Reactivar la mesa ${mesa.numero}`}
                            onClick={() => ejecutar(() => mesaService.cambiarEstado(mesa.id, true), `Mesa ${mesa.numero} reactivada.`)}>
                            Reactivar
                          </Button>
                          <Button size="sm" variant="outline" className="min-h-11 flex-1 border-2" disabled={procesando}
                            aria-label={`Editar la mesa ${mesa.numero}`}
                            onClick={() => setFormulario({ mesa })}>
                            <Pencil className="h-4 w-4" aria-hidden="true" /> Editar
                          </Button>
                        </div>
                      </CardContent>
                    </Card>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section aria-labelledby="cuentas-titulo" className="space-y-4">
            <h3 id="cuentas-titulo" className="flex items-center gap-2 font-display text-2xl font-extrabold text-brand-ink">
              <ConciergeBell className="h-6 w-6 text-brand-orange" aria-hidden="true" /> Cuentas abiertas
            </h3>
            {!salon.cargando && cuentas.length === 0 ? (
              <EmptyState icon={ConciergeBell} title="No hay cuentas abiertas" description="Cuando el mozo abra una cuenta en una mesa, aparecerá aquí con sus pedidos." />
            ) : (
              <ul className="space-y-4">
                {cuentas.map((cuenta) => {
                  const apertura = aperturaCuenta(cuenta.abierta_at);
                  return (
                    <li key={cuenta.id} data-cuenta-sede={cuenta.id}>
                      <Card className="min-w-0">
                        <CardContent className="space-y-4 p-5">
                          <div className="flex flex-wrap items-start justify-between gap-3">
                            <div>
                              <h4 className="font-display text-xl font-extrabold text-brand-ink">Mesa {cuenta.mesa_numero}</h4>
                              {apertura && (
                                <p className="flex items-center gap-1.5 text-sm font-medium text-brand-muted">
                                  <Clock className="h-4 w-4" aria-hidden="true" />
                                  Abierta a las {apertura.hora}{apertura.hace ? " · " + apertura.hace : ""}
                                </p>
                              )}
                            </div>
                            <span className="font-display text-2xl font-extrabold tabular-nums text-brand-orange">{formatearPrecio(cuenta.total)}</span>
                          </div>
                          <ul className="divide-y divide-brand-line border-t border-brand-line">
                            {(cuenta.pedidos || []).map((pedido) => {
                              const info = etiquetaPedido(pedido);
                              return (
                                <li key={pedido.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-base">
                                  <span className="font-mono font-bold text-brand-ink">{pedido.codigo}</span>
                                  <span className="flex flex-wrap items-center gap-2">
                                    <Badge variant={info.variante}>{info.etiqueta}</Badge>
                                    {pedido.estado === "LISTO" && (
                                      <Button size="sm" variant="orange" className="min-h-11" disabled={procesando}
                                        onClick={() => ejecutar(() => salonService.entregarPedido(pedido.id), `Pedido ${pedido.codigo} entregado.`)}>
                                        Marcar entregado
                                      </Button>
                                    )}
                                  </span>
                                </li>
                              );
                            })}
                          </ul>
                        </CardContent>
                      </Card>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </div>
      )}

      {formulario && <FormularioMesa mesa={formulario.mesa} onCerrar={() => setFormulario(null)} onGuardado={guardada} />}

      <Modal open={Boolean(aDesactivar)} onClose={() => !procesando && setADesactivar(null)} title={aDesactivar ? `¿Desactivar la mesa ${aDesactivar.numero}?` : "Desactivar mesa"}>
        <div className="space-y-5">
          <p className="text-base text-brand-ink">
            La mesa dejará de ofrecerse en reservas nuevas y de asignarse sola. No se borra: sus reservas y cuentas anteriores se conservan y puedes reactivarla cuando quieras.
          </p>
          {errorDesactivar && <Alert variant="error">{errorDesactivar}</Alert>}
          <div className="flex flex-col gap-3">
            <Button variant="orange" className="min-h-12 w-full text-base" disabled={procesando} onClick={desactivar}>
              {procesando ? "Desactivando..." : "Sí, desactivar la mesa"}
            </Button>
            <Button variant="outline" className="min-h-12 w-full border-2 text-base" disabled={procesando} onClick={() => setADesactivar(null)}>
              No, dejarla activa
            </Button>
          </div>
        </div>
      </Modal>

      {vista === "reservas" && (
        <div role="tabpanel" id="panel-reservas" aria-labelledby="vista-reservas">
          <AgendaReservas version={version} procesando={procesando} onAccion={ejecutar} />
        </div>
      )}
    </div>
  );
}
