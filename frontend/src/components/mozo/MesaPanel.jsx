import { formatearHora12 } from "@/utils/fechaHora";
import { useCallback, useEffect, useState } from "react";
import { Banknote, CircleCheck, Clock, CreditCard, Plus, Receipt, UtensilsCrossed, Users } from "lucide-react";
import { salonService } from "@/services/salonService";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { aperturaCuenta } from "@/utils/aperturaCuenta";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Alert, EmptyState, Spinner } from "@/components/ui/Spinner";
import { ESTADO_MESA, etiquetaPedido } from "./etiquetas";
import { TomarPedido } from "./TomarPedido";
import { formatearNombre } from "@/utils/nombres";
import { cn } from "@/lib/utils";

function mensajeDe(err) {
  return getErrorMessage(err);
}

const METODOS = [
  { valor: "EFECTIVO", etiqueta: "Efectivo", icono: Banknote },
  { valor: "TARJETA", etiqueta: "Tarjeta", icono: CreditCard },
];

/** Pedidos que aún no se entregaron ni se cancelaron: impiden cerrar la cuenta. */
function pedidosPendientes(pedidos) {
  return pedidos.filter((p) => !["ENTREGADO", "CANCELADO"].includes(p.estado));
}

/** Contenido del diálogo de una mesa: abrir cuenta, pedidos por rondas, entrega y cobro. */
export function MesaPanel({ mesa, usuario, onCambio }) {
  const esMiCuenta = Boolean(mesa.cuenta) && mesa.cuenta.mozo_id === usuario.id;
  const [detalle, setDetalle] = useState(null);
  const [vista, setVista] = useState("cuenta");
  const [procesando, setProcesando] = useState(false);
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState(null);
  const [metodo, setMetodo] = useState("EFECTIVO");
  const [aCancelar, setACancelar] = useState(null);

  const cargarDetalle = useCallback(async () => {
    if (!esMiCuenta) return;
    try {
      setDetalle(await salonService.obtenerCuenta(mesa.cuenta.id));
      setError("");
    } catch (err) {
      setError(mensajeDe(err));
    }
  }, [esMiCuenta, mesa.cuenta?.id]);

  useEffect(() => {
    cargarDetalle();
  }, [cargarDetalle, mesa.cuenta?.total, mesa.estado]);

  const ejecutar = async (accion) => {
    setProcesando(true);
    setError("");
    try {
      await accion();
      await cargarDetalle();
      onCambio();
      return true;
    } catch (err) {
      // Los errores del servidor solo aparecen después de una acción de la persona.
      setError(mensajeDe(err));
      return false;
    } finally {
      setProcesando(false);
    }
  };

  const abrirCuenta = async (extra = {}) => {
    setProcesando(true);
    setError("");
    setAviso(null);
    try {
      await salonService.abrirCuenta({ mesa_id: mesa.id, ...extra });
      onCambio();
    } catch (err) {
      const datos = err?.response?.data;
      if (err?.response?.status === 409 && datos?.codigo === "aviso_reserva_proxima") {
        setAviso(datos);
      } else {
        setError(mensajeDe(err));
        onCambio();
      }
    } finally {
      setProcesando(false);
    }
  };

  const cargando = esMiCuenta && !detalle && !error;
  const estado = ESTADO_MESA[mesa.estado] || ESTADO_MESA.LIBRE;
  const pedidos = detalle?.pedidos || [];
  const pendientes = pedidosPendientes(pedidos);
  const apertura = mesa.cuenta ? aperturaCuenta(mesa.cuenta.abierta_at) : null;
  const volverACuenta = () => {
    setError("");
    setVista("cuenta");
  };

  return (
    <div className="space-y-5" data-panel-mesa={mesa.numero}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl bg-brand-cream p-3">
        <Badge variant={estado.variante} className="px-3 py-1.5 text-base">{estado.etiqueta}</Badge>
        <span className="flex items-center gap-1.5 text-base font-medium text-brand-ink">
          <Users className="h-5 w-5" aria-hidden="true" /> Capacidad: {mesa.capacidad} {mesa.capacidad === 1 ? "persona" : "personas"}
        </span>
        {apertura && (
          <span className="flex items-center gap-1.5 text-base font-medium text-brand-ink">
            <Clock className="h-5 w-5" aria-hidden="true" /> Abierta a las {apertura.hora}{apertura.hace ? " · " + apertura.hace : ""}
          </span>
        )}
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {/* Mesa sin cuenta: abrir o liberar */}
      {!mesa.cuenta && (
        <div className="space-y-3">
          {mesa.reserva_proxima && (
            <Alert variant="info">
              Reserva de {formatearNombre(mesa.reserva_proxima.cliente_nombre) || "un cliente"} a las {formatearHora12(mesa.reserva_proxima.hora)}.
            </Alert>
          )}
          {aviso && (
            <Alert variant="warning">
              <p>{aviso.error}</p>
              <Button className="mt-3 min-h-11" variant="orange" disabled={procesando} onClick={() => abrirCuenta({ confirmar_aviso_reserva: true })}>
                Confirmo que el cliente terminará a tiempo
              </Button>
            </Alert>
          )}
          {mesa.reserva_asistio ? (
            <Button variant="orange" className="min-h-12 w-full text-base font-bold" disabled={procesando}
              onClick={() => abrirCuenta({ reserva_id: mesa.reserva_asistio.id })}>
              Abrir cuenta de la reserva de {formatearNombre(mesa.reserva_asistio.cliente_nombre) || "el cliente"}
            </Button>
          ) : mesa.estado === "OCUPADA" ? (
            <>
              <p className="text-base text-brand-muted">La mesa figura ocupada pero no tiene una cuenta abierta.</p>
              <Button variant="outline" className="min-h-12 w-full border-2 text-base" disabled={procesando}
                onClick={() => ejecutar(() => salonService.liberarMesa(mesa.id))}>
                Liberar mesa
              </Button>
            </>
          ) : (
            <Button variant="orange" className="min-h-12 w-full text-base font-bold" disabled={procesando} onClick={() => abrirCuenta()}>
              {procesando ? "Abriendo…" : "Abrir cuenta"}
            </Button>
          )}
        </div>
      )}

      {/* Cuenta de otro mozo: solo lectura */}
      {mesa.cuenta && !esMiCuenta && (
        <Alert variant="info">
          Esta cuenta la atiende otro mozo (total {formatearPrecio(mesa.cuenta.total)}). Solo quien la abrió puede operarla.
        </Alert>
      )}

      {/* Mi cuenta */}
      {esMiCuenta && cargando && <div className="flex justify-center py-6"><Spinner label="Cargando la cuenta" /></div>}
      {esMiCuenta && !cargando && detalle && vista === "cuenta" && (
        <div className="space-y-5">
          {pedidos.length === 0 ? (
            <EmptyState title="Aún no hay pedidos" description="Toma el primer pedido de esta mesa." />
          ) : (
            <ul className="space-y-3" aria-label="Pedidos de la cuenta">
              {pedidos.map((pedido) => {
                const info = etiquetaPedido(pedido);
                const confirmando = aCancelar === pedido.id;
                const listo = pedido.estado === "LISTO";
                return (
                  <li
                    key={pedido.id}
                    data-pedido-mesa={pedido.codigo}
                    className={cn("rounded-xl border-2 bg-brand-surface p-4", listo ? "border-brand-success" : "border-brand-line", pedido.estado === "CANCELADO" && "border-dashed bg-brand-cream")}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-lg font-bold text-brand-ink">{pedido.codigo}</span>
                      <Badge variant={info.variante} className="px-3 py-1.5 text-base">{info.etiqueta}</Badge>
                    </div>
                    <ul className="mt-3 space-y-1.5">
                      {pedido.items.map((item, i) => (
                        <li key={i} className="flex items-baseline gap-3 text-base text-brand-ink">
                          <span className="min-w-8 text-right font-display text-xl font-extrabold tabular-nums text-brand-orange">{item.cantidad}×</span>
                          <span className="min-w-0 flex-1 font-medium">{item.nombre_producto}</span>
                        </li>
                      ))}
                    </ul>
                    <p className="mt-3 text-base font-bold text-brand-ink">Subtotal: {formatearPrecio(pedido.total)}</p>

                    {confirmando ? (
                      <div className="mt-3 space-y-3 rounded-lg border-2 border-brand-error bg-brand-surface p-3" data-confirmar-cancelacion>
                        <p className="text-base font-semibold text-brand-ink">
                          ¿Cancelar el pedido {pedido.codigo}? Se quitarán {pedido.items.length} {pedido.items.length === 1 ? "plato" : "platos"} ({formatearPrecio(pedido.total)}) de la cuenta.
                        </p>
                        <div className="flex flex-col gap-2 sm:flex-row">
                          <Button size="sm" variant="orange" className="min-h-11 flex-1" disabled={procesando}
                            onClick={async () => {
                              if (await ejecutar(() => salonService.cancelarPedido(pedido.id))) setACancelar(null);
                            }}>
                            Sí, cancelar pedido
                          </Button>
                          <Button size="sm" variant="outline" className="min-h-11 flex-1 border-2" disabled={procesando} onClick={() => setACancelar(null)}>
                            No, conservarlo
                          </Button>
                        </div>
                      </div>
                    ) : (
                      <div className="mt-3 flex flex-wrap gap-2">
                        {pedido.estado === "RECIBIDO" && !pedido.enviado_cocina_at && (
                          <Button size="sm" variant="orange" className="min-h-11" disabled={procesando}
                            onClick={() => ejecutar(() => salonService.enviarACocina(pedido.id))}>
                            Enviar a cocina
                          </Button>
                        )}
                        {pedido.estado === "LISTO" && (
                          <Button size="sm" variant="orange" className="min-h-11" disabled={procesando}
                            onClick={() => ejecutar(() => salonService.entregarPedido(pedido.id))}>
                            <CircleCheck className="h-4 w-4" aria-hidden="true" /> Marcar entregado
                          </Button>
                        )}
                        {pedido.estado === "RECIBIDO" && (
                          <Button size="sm" variant="ghost" className="min-h-11 text-brand-muted underline underline-offset-4" disabled={procesando}
                            onClick={() => setACancelar(pedido.id)}>
                            Cancelar pedido
                          </Button>
                        )}
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}

          <div className="space-y-3 border-t-2 border-brand-line pt-4">
            <p className="flex items-baseline justify-between gap-3 font-display text-xl font-extrabold text-brand-ink" data-total-cuenta>
              <span>Total de la cuenta:</span>
              <span className="tabular-nums text-brand-orange">{formatearPrecio(detalle.total)}</span>
            </p>
            {pendientes.length > 0 && (
              <p className="flex items-center gap-2 rounded-lg bg-brand-cream px-3 py-2 text-base font-medium text-brand-ink">
                <UtensilsCrossed className="h-5 w-5 shrink-0 text-brand-brick" aria-hidden="true" />
                Para cerrar la cuenta faltan pedidos por entregar: {pendientes.length}
              </p>
            )}
            <div className="flex flex-col gap-2 sm:flex-row">
              <Button variant="orange" className="min-h-12 flex-1 text-base font-bold" disabled={procesando} onClick={() => { setError(""); setVista("pedido"); }}>
                <Plus className="h-5 w-5" aria-hidden="true" /> Agregar pedido
              </Button>
              <Button variant="outline" className="min-h-12 flex-1 border-2 text-base font-bold" disabled={procesando} onClick={() => { setError(""); setVista("cierre"); }}>
                <Receipt className="h-5 w-5" aria-hidden="true" /> Cerrar cuenta
              </Button>
            </div>
          </div>
        </div>
      )}

      {esMiCuenta && detalle && vista === "pedido" && (
        <TomarPedido
          sedeId={usuario.sede_id}
          enviando={procesando}
          onCancelar={volverACuenta}
          onConfirmar={async (items) => {
            if (await ejecutar(() => salonService.tomarPedido(detalle.id, items))) setVista("cuenta");
          }}
        />
      )}

      {esMiCuenta && detalle && vista === "cierre" && (
        <section aria-labelledby="titulo-cierre" className="space-y-4">
          <h3 id="titulo-cierre" className="font-display text-2xl font-extrabold text-brand-ink">Cobro presencial</h3>
          <div className="rounded-xl border border-brand-line bg-brand-surface p-4">
            <p className="text-sm font-semibold text-brand-muted">Total a cobrar</p>
            <p className="font-display text-4xl font-extrabold tabular-nums text-brand-orange">{formatearPrecio(detalle.total)}</p>
            <p className="mt-1 text-base text-brand-muted">
              Mesa {mesa.numero} · {pedidos.filter((p) => p.estado === "ENTREGADO").length} pedido(s) entregado(s)
            </p>
          </div>

          <fieldset>
            <legend className="mb-2 text-base font-bold text-brand-ink">Método de pago</legend>
            <label className="sr-only" htmlFor="metodo-cobro">Método de pago</label>
            <div className="grid grid-cols-2 gap-2" role="group">
              {METODOS.map(({ valor, etiqueta, icono: Icono }) => (
                <button
                  key={valor}
                  type="button"
                  aria-pressed={metodo === valor}
                  onClick={() => setMetodo(valor)}
                  className={cn(
                    "flex min-h-14 items-center justify-center gap-2 rounded-xl border-2 text-base font-bold transition-colors focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold",
                    metodo === valor ? "border-brand-brick bg-brand-brick text-brand-surface" : "border-brand-line bg-brand-surface text-brand-ink hover:border-brand-brick"
                  )}
                >
                  <Icono className="h-5 w-5" aria-hidden="true" /> {etiqueta}
                </button>
              ))}
            </div>
            {/* Control equivalente para lectores de pantalla y para las pruebas: elige el mismo método. */}
            <select id="metodo-cobro" className="sr-only" value={metodo} onChange={(e) => setMetodo(e.target.value)}>
              <option value="EFECTIVO">Efectivo</option>
              <option value="TARJETA">Tarjeta</option>
            </select>
          </fieldset>

          {pendientes.length > 0 && (
            <p className="flex items-center gap-2 rounded-lg bg-brand-cream px-3 py-3 text-base font-semibold text-brand-ink" data-faltan-pedidos>
              <UtensilsCrossed className="h-5 w-5 shrink-0 text-brand-brick" aria-hidden="true" />
              Faltan pedidos por entregar: {pendientes.length}
            </p>
          )}

          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button variant="ghost" className="min-h-12 text-base" disabled={procesando} onClick={volverACuenta}>Volver</Button>
            <Button variant="orange" className="min-h-12 px-6 text-base font-bold" disabled={procesando || pendientes.length > 0}
              onClick={async () => {
                let cierre = null;
                const cerrada = await ejecutar(async () => {
                  cierre = await salonService.cerrarCuenta(detalle.id, metodo);
                });
                if (cerrada) onCambio(true, { mesa: mesa.numero, pedidos: cierre?.pedidos_cobrados ?? [] });
              }}>
              {procesando ? "Cobrando…" : "Registrar cobro y cerrar"}
            </Button>
          </div>
        </section>
      )}
    </div>
  );
}
