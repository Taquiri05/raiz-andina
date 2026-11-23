import { useCallback, useEffect, useMemo, useState } from "react";
import { Armchair, Clock, ConciergeBell, Pencil, Plus, Power, Users } from "lucide-react";
import { useOutletContext } from "react-router-dom";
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
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { PanelTitulo } from "@/components/admin/PanelTitulo";
import { cn } from "@/lib/utils";

const VISTAS = [
  { id: "salon", etiqueta: "Salón", icono: Armchair },
  { id: "reservas", etiqueta: "Reservas", icono: ConciergeBell },
];

// Punto de color del estado en los contadores; el estado de cada mesa ya va como etiqueta.
const PUNTO_ESTADO = {
  LIBRE: "bg-brand-success",
  RESERVADA: "bg-brand-gold",
  OCUPADA: "bg-brand-error",
};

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
    <div className="w-full min-w-0 space-y-7" data-pantalla="mesas-sede">
      <PanelTitulo titulo="Mesas de la sede">Estado del salón, cuentas abiertas y reservas de cualquier día.</PanelTitulo>

      <div role="tablist" aria-label="Vistas de la pestaña Mesas" className="flex gap-1 rounded-xl border border-brand-line bg-brand-surface p-1 shadow-card sm:inline-flex">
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
              "flex min-h-12 flex-1 items-center justify-center gap-2 rounded-lg px-6 text-base font-bold transition-colors focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold sm:flex-none",
              vista === id ? "bg-brand-brick text-brand-surface" : "text-brand-ink hover:bg-brand-cream"
            )}
          >
            <Icono className="h-5 w-5" aria-hidden="true" />
            {etiqueta}
          </button>
        ))}
      </div>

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
        <div role="tabpanel" id="panel-salon" aria-labelledby="vista-salon" className="space-y-8">
          <ul className="grid grid-cols-1 gap-3 min-[400px]:grid-cols-3" aria-label="Resumen de mesas" data-resumen-mesas>
            {[
              ["LIBRE", "Libres"],
              ["OCUPADA", "Ocupadas"],
              ["RESERVADA", "Reservadas"],
            ].map(([estado, etiqueta]) => (
              <li key={estado} className="flex items-center justify-between gap-3 rounded-xl border border-brand-line bg-brand-surface p-4 shadow-card min-[400px]:block">
                <p className="font-display text-3xl font-extrabold tabular-nums text-brand-ink">{conteo[estado]}</p>
                <p className="flex items-center gap-2 text-base font-semibold text-brand-muted">
                  <span className={cn("h-3 w-3 shrink-0 rounded-full", PUNTO_ESTADO[estado])} aria-hidden="true" />
                  {etiqueta}
                </p>
              </li>
            ))}
          </ul>

          <section aria-labelledby="mesas-titulo" className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 id="mesas-titulo" className="flex items-center gap-2 font-display text-2xl font-extrabold text-brand-ink">
                <Armchair className="h-6 w-6 text-brand-orange" aria-hidden="true" /> Mesas
              </h3>
              <Button variant="orange" className="min-h-11 text-base font-bold" onClick={() => setFormulario({ mesa: null })}>
                <Plus className="h-5 w-5" aria-hidden="true" /> Agregar mesa
              </Button>
            </div>
            {salon.cargando ? (
              <LoadingPage message="Cargando las mesas…" />
            ) : mesas.length === 0 && !salon.error ? (
              <EmptyState icon={Armchair} title="Sin mesas activas" description="Registra las mesas de la sede para empezar a atender en salón." />
            ) : (
              <ul className="grid gap-4 min-[420px]:grid-cols-2 xl:grid-cols-3">
                {mesas.map((mesa) => {
                  const estado = ESTADO_MESA[mesa.estado] || ESTADO_MESA.LIBRE;
                  const apertura = mesa.cuenta ? aperturaCuenta(mesa.cuenta.abierta_at) : null;
                  return (
                    <li key={mesa.id} data-mesa-sede={mesa.numero}>
                      <Card className="h-full min-w-0">
                        <CardContent className="flex h-full flex-col gap-3 p-5">
                          <div className="flex items-start justify-between gap-3">
                            <h4 className="font-display text-2xl font-extrabold text-brand-ink">Mesa {mesa.numero}</h4>
                            <Badge variant={estado.variante} className="px-3 py-1.5 text-base">{estado.etiqueta}</Badge>
                          </div>
                          <p className="flex items-center gap-2 text-base font-medium text-brand-muted">
                            <Users className="h-5 w-5" aria-hidden="true" />
                            {mesa.capacidad} {mesa.capacidad === 1 ? "persona" : "personas"}
                          </p>
                          {mesa.cuenta && (
                            <div className="rounded-lg bg-brand-cream p-3">
                              <p className="text-base font-bold text-brand-ink">
                                Cuenta abierta: <span className="font-display text-xl tabular-nums text-brand-orange">{formatearPrecio(mesa.cuenta.total)}</span>
                              </p>
                              {apertura && (
                                <p className="mt-0.5 flex items-center gap-1.5 text-sm font-medium text-brand-muted">
                                  <Clock className="h-4 w-4" aria-hidden="true" />
                                  Abierta a las {apertura.hora}{apertura.hace ? " · " + apertura.hace : ""}
                                </p>
                              )}
                            </div>
                          )}
                          {mesa.estado === "OCUPADA" && !mesa.cuenta && (
                            <Button size="sm" variant="outline" className="mt-auto min-h-11 w-full border-2" disabled={procesando}
                              onClick={() => ejecutar(() => salonService.liberarMesa(mesa.id), `Mesa ${mesa.numero} liberada.`)}>
                              Liberar mesa
                            </Button>
                          )}
                          <div className="mt-auto flex flex-wrap gap-2 border-t border-brand-line pt-3">
                            <Button size="sm" variant="outline" className="min-h-11 flex-1 border-2" disabled={procesando || !tipoDe(mesa.id)}
                              aria-label={`Editar la mesa ${mesa.numero}`}
                              onClick={() => setFormulario({ mesa: tipoDe(mesa.id) })}>
                              <Pencil className="h-4 w-4" aria-hidden="true" /> Editar
                            </Button>
                            <Button size="sm" variant="ghost" className="min-h-11 flex-1 text-brand-muted underline underline-offset-4" disabled={procesando}
                              aria-label={`Desactivar la mesa ${mesa.numero}`}
                              onClick={() => { setErrorDesactivar(""); setADesactivar(mesa); }}>
                              <Power className="h-4 w-4" aria-hidden="true" /> Desactivar
                            </Button>
                          </div>
                        </CardContent>
                      </Card>
                    </li>
                  );
                })}
              </ul>
            )}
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
