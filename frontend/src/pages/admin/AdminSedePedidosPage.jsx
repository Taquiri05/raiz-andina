import { useEffect, useState } from "react";
import { useOutletContext, useSearchParams } from "react-router-dom";
import { CheckCircle2, ClipboardList, Eye } from "lucide-react";
import { adminService } from "@/services/adminService";
import { pedidoService } from "@/services/pedidoService";
import { ReembolsarPago } from "@/components/admin/ReembolsarPago";
import { DevolucionManual } from "@/components/admin/DevolucionManual";
import { getErrorMessage } from "@/services/api";
import { ESTADOS_PEDIDO_CLIENTE, ESTADOS_PAGO, MODALIDAD_LABELS } from "@/utils/constants";
import { formatearPrecio, formatearDateTime } from "@/utils/formatters";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { PanelTitulo } from "@/components/admin/PanelTitulo";
import { formatearTelefono } from "@/utils/peru";
import { Modal } from "@/components/admin/AdminCards";
import { Paginador } from "@/components/admin/Paginador";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent } from "@/components/ui/Card";
import { LoadingPage, Alert, EmptyState, Spinner } from "@/components/ui/Spinner";
import { formatearNombre } from "@/utils/nombres";

const ESTADOS_FILTRO = ["RECIBIDO", "EN_PREPARACION", "LISTO", "ENTREGADO", "CANCELADO"];
const ESTADOS_PAGO_FILTRO = ["PENDIENTE", "CONFIRMADO", "FALLIDO", "REEMBOLSADO"];
const TAMANO_PAGINA = 20;

function nombreCliente(pedido) {
  if (pedido.cliente_nombre) return formatearNombre(pedido.cliente_nombre);
  if (pedido.invitado_nombre) return formatearNombre(pedido.invitado_nombre);
  if (pedido.usuario?.nombre) return formatearNombre(pedido.usuario.nombre);
  const numeroMesa = pedido.mesa_numero ?? pedido.mesa?.numero;
  if (numeroMesa != null) return `Mesa ${numeroMesa}`;
  if (pedido.modalidad === "EN_MESA") return "Pedido de mesa";
  return pedido.usuario_id != null ? `Cliente #${pedido.usuario_id}` : "Cliente sin identificar";
}

/** «Recibido → En preparación»: nombres legibles, nunca el identificador interno del estado. */
function etiquetaEstado(estado) {
  return ESTADOS_PEDIDO_CLIENTE[estado]?.label || String(estado || "").replace(/_/g, " ").toLowerCase().replace(/^./, (c) => c.toUpperCase());
}

function textoCambioEstado(h) {
  return h.estado_anterior ? etiquetaEstado(h.estado_anterior) + " → " + etiquetaEstado(h.estado_nuevo) : "Pedido " + etiquetaEstado(h.estado_nuevo).toLowerCase();
}

const TITULO_MODAL = "text-sm font-bold uppercase tracking-wide text-brand-muted";

/**
 * /admin/sede/pedidos — Pedidos de la sede administrada (RF-PED-07) y marcar
 * ENTREGADO (RF-KDS-06, HU-33): a diferencia del tablero de cocina (Paso 12),
 * acá no hace falta tiempo real — refrescar tras cada acción alcanza.
 */
export default function AdminSedePedidosPage() {
  const { sedeId } = useOutletContext();

  const [resultado, setResultado] = useState({ items: [], total: 0, page: 1, pages: 1 });
  const pedidos = resultado.items;
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filtros, setFiltros] = useState({ estado: "", estado_pago: "", fecha_desde: "", fecha_hasta: "" });
  const [pagina, setPagina] = useState(1);
  // Cambiar un filtro siempre vuelve a la primera página.
  const cambiarFiltros = (actualizar) => {
    setPagina(1);
    setFiltros(actualizar);
  };
  const [detalle, setDetalle] = useState(null);
  const [parametros, setParametros] = useSearchParams();
  const [cargandoDetalle, setCargandoDetalle] = useState(false);
  const [idsEnVuelo, setIdsEnVuelo] = useState(new Set());
  const filtroPorDevolver = filtros.estado === "CANCELADO" && filtros.estado_pago === "CONFIRMADO";

  const cargar = async () => {
    setLoading(true);
    setError("");
    try {
      const params = { sede_id: sedeId, page: pagina, page_size: TAMANO_PAGINA };
      if (filtros.estado) params.estado = filtros.estado;
      if (filtros.estado_pago) params.estado_pago = filtros.estado_pago;
      if (filtros.fecha_desde) params.fecha_desde = filtros.fecha_desde;
      if (filtros.fecha_hasta) params.fecha_hasta = filtros.fecha_hasta;
      const datos = await adminService.listarPedidos(params);
      if (datos.items.length === 0 && datos.total > 0 && pagina > 1) {
        // La página pedida quedó vacía (p. ej. se entregó el último de ella).
        setPagina(datos.pages);
        return;
      }
      setResultado(datos);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (sedeId) cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sedeId, filtros, pagina]);

  const verDetalle = async (pedidoId) => {
    setCargandoDetalle(true);
    try {
      const datos = await adminService.obtenerPedido(pedidoId);
      setDetalle(datos);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargandoDetalle(false);
    }
  };

  // Enlace desde Inventario («?pedido=<id>»): abre el detalle una vez y limpia el parámetro de la dirección.
  const pedidoEnlazado = parametros.get("pedido");
  useEffect(() => {
    const id = Number(pedidoEnlazado);
    if (sedeId && Number.isInteger(id) && id > 0) {
      verDetalle(id);
      setParametros({}, { replace: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pedidoEnlazado, sedeId]);

  const marcarEntregado = async (pedidoId) => {
    setIdsEnVuelo((prev) => new Set(prev).add(pedidoId));
    try {
      await pedidoService.cambiarEstado(pedidoId, "ENTREGADO");
      setDetalle(null);
      await cargar();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIdsEnVuelo((prev) => {
        const copia = new Set(prev);
        copia.delete(pedidoId);
        return copia;
      });
    }
  };

  return (
    <div>
      <PanelTitulo titulo="Pedidos de la sede" className="mb-5">
        Sigue cada pedido, revisa el pago y márcalo como entregado cuando salga de cocina.
      </PanelTitulo>
      <div className="mb-6 flex flex-wrap items-center gap-3 rounded-xl border border-brand-line bg-brand-surface p-3 shadow-card">
        <div className="flex flex-wrap items-center gap-2">
          <Select
            aria-label="Filtrar por estado del pedido"
            className="w-40"
            value={filtros.estado}
            onChange={(e) => cambiarFiltros((f) => ({ ...f, estado: e.target.value }))}
          >
            <option value="">Todos los estados</option>
            {ESTADOS_FILTRO.map((e) => (
              <option key={e} value={e}>
                {ESTADOS_PEDIDO_CLIENTE[e]?.label || e}
              </option>
            ))}
          </Select>
          <label className="flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border border-brand-line bg-brand-surface px-3 text-base font-medium text-brand-ink focus-within:outline-none focus-within:ring-[3px] focus-within:ring-brand-accent">
            <input
              type="checkbox"
              data-filtro-por-devolver
              checked={filtroPorDevolver}
              onChange={() =>
              cambiarFiltros((f) =>
                f.estado === "CANCELADO" && f.estado_pago === "CONFIRMADO"
                  ? { ...f, estado: "", estado_pago: "" }
                  : { ...f, estado: "CANCELADO", estado_pago: "CONFIRMADO" }
              )
            }
            />
            Mostrar pagados y cancelados
          </label>
          <Select
            aria-label="Filtrar por estado de pago"
            className="w-40"
            value={filtros.estado_pago}
            onChange={(e) => cambiarFiltros((f) => ({ ...f, estado_pago: e.target.value }))}
          >
            <option value="">Todo pago</option>
            {ESTADOS_PAGO_FILTRO.map((e) => (
              <option key={e} value={e}>
                {ESTADOS_PAGO[e]?.label || e}
              </option>
            ))}
          </Select>
          <input
            type="date"
            value={filtros.fecha_desde}
            onChange={(e) => cambiarFiltros((f) => ({ ...f, fecha_desde: e.target.value }))}
            className="min-h-11 rounded-lg border border-brand-line bg-brand-surface px-3 text-base text-brand-ink focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent"
            aria-label="Desde"
          />
          <input
            type="date"
            value={filtros.fecha_hasta}
            onChange={(e) => cambiarFiltros((f) => ({ ...f, fecha_hasta: e.target.value }))}
            className="min-h-11 rounded-lg border border-brand-line bg-brand-surface px-3 text-base text-brand-ink focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent"
            aria-label="Hasta"
          />
        </div>
      </div>

      {error && <Alert variant="error" className="mb-4">{error}</Alert>}

      {loading ? (
        <LoadingPage message="Cargando pedidos..." />
      ) : pedidos.length === 0 ? (
        <EmptyState icon={ClipboardList} title="No hay pedidos con estos filtros" description="Prueba con otro estado o amplía el rango de fechas." />
      ) : (
        <div className="grid gap-3">
          {pedidos.map((p) => {
            const estadoInfo = ESTADOS_PEDIDO_CLIENTE[p.estado] || {};
            const estadoPagoInfo = ESTADOS_PAGO[p.estado_pago] || {};
            const enVuelo = idsEnVuelo.has(p.id);
            return (
              <Card key={p.id} data-codigo={p.codigo}>
                <CardContent className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-4 gap-y-4 p-5 lg:grid-cols-[minmax(0,1fr)_8rem_17rem] lg:items-center">
                  <div className="min-w-0 space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-display text-xl font-extrabold tracking-wide text-brand-ink">{p.codigo}</span>
                      <Badge className={estadoInfo.color}>{estadoInfo.label || p.estado}</Badge>
                      <Badge variant={estadoPagoInfo.variant}>{estadoPagoInfo.label || p.estado_pago}</Badge>
                    </div>
                    <p className="text-lg font-semibold text-brand-ink">{nombreCliente(p)}</p>
                    <p className="text-sm text-brand-muted">
                      {MODALIDAD_LABELS[p.modalidad] || p.modalidad} · {formatearDateTime(p.created_at)}
                    </p>
                  </div>
                  <span className="justify-self-end whitespace-nowrap font-display text-2xl font-extrabold tabular-nums text-brand-orange lg:col-start-2">{formatearPrecio(p.total)}</span>
                  <div className="col-span-2 flex flex-wrap gap-2 lg:col-span-1 lg:col-start-3 lg:justify-end">
                    <Button variant="outline" size="sm" className="min-h-11 border-2" onClick={() => verDetalle(p.id)}>
                      <Eye className="h-4 w-4" />
                      Ver
                    </Button>
                    {p.estado === "LISTO" && (
                      <Button
                        variant="orange"
                        size="sm"
                        className="min-h-11"
                        onClick={() => marcarEntregado(p.id)}
                        disabled={enVuelo}
                      >
                        {enVuelo ? <Spinner size="sm" /> : <CheckCircle2 className="h-4 w-4" />}
                        Marcar entregado
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {!loading && resultado.total > 0 && (
        <Paginador total={resultado.total} page={resultado.page} pages={resultado.pages} onChange={setPagina} etiqueta="pedidos" />
      )}

      <Modal open={Boolean(detalle) || cargandoDetalle} onClose={() => setDetalle(null)} title={detalle?.codigo || "Pedido"}>
        {cargandoDetalle || !detalle ? (
          <Spinner />
        ) : (
          <div className="space-y-5">
            <div className="flex items-center gap-2 flex-wrap">
              <Badge className={(ESTADOS_PEDIDO_CLIENTE[detalle.estado] || {}).color}>
                {(ESTADOS_PEDIDO_CLIENTE[detalle.estado] || {}).label || detalle.estado}
              </Badge>
              <Badge variant={(ESTADOS_PAGO[detalle.estado_pago] || {}).variant}>
                {(ESTADOS_PAGO[detalle.estado_pago] || {}).label || detalle.estado_pago}
              </Badge>
            </div>

            <DevolucionManual
              pedido={detalle}
              onRegistrada={() => {
                verDetalle(detalle.id);
                cargar();
              }}
            />
            <ReembolsarPago
              pedido={detalle}
              onReembolsado={() => {
                verDetalle(detalle.id);
                cargar();
              }}
            />

            <section className="space-y-1 border-t border-brand-line pt-4" aria-label="Cliente">
              <h4 className={TITULO_MODAL}>Cliente</h4>
              <p className="text-lg font-semibold text-brand-ink">{nombreCliente(detalle)}</p>
              <p className="text-base text-brand-muted">
                {[
                  formatearTelefono(detalle.invitado_telefono || detalle.usuario?.telefono),
                  detalle.invitado_email || detalle.usuario?.email,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
              <p className="text-base text-brand-muted">
                {MODALIDAD_LABELS[detalle.modalidad] || detalle.modalidad}
                {detalle.direccion_entrega && " · " + detalle.direccion_entrega}
              </p>
            </section>

            <section className="border-t border-brand-line pt-4" aria-label="Ítems y total">
              <h4 className={TITULO_MODAL + " mb-2"}>Ítems</h4>
              {(detalle.items || []).map((item) => (
                <div key={item.id} className="flex justify-between gap-3 py-1 text-base text-brand-ink">
                  <span>
                    {item.cantidad}x {item.nombre_producto}
                  </span>
                  <span>{formatearPrecio(item.subtotal)}</span>
                </div>
              ))}
              <div className="mt-3 flex items-baseline justify-between border-t border-brand-line pt-3 font-display text-xl font-extrabold text-brand-orange">
                <span>Total</span>
                <span className="tabular-nums">{formatearPrecio(detalle.total)}</span>
              </div>
            </section>

            <section className="border-t border-brand-line pt-4" aria-label="Historial de estados">
              <h4 className={TITULO_MODAL + " mb-2"}>Historial de estados</h4>
              <ul className="space-y-2 text-base text-brand-ink">
                {(detalle.historial_estados || []).map((h) => (
                  <li key={h.id} className="flex flex-wrap items-baseline justify-between gap-x-3">
                    <span className="font-semibold">{textoCambioEstado(h)}</span>
                    <span className="text-sm text-brand-muted">{formatearFechaHora12(h.created_at)}</span>
                  </li>
                ))}
              </ul>
            </section>

            <div className="sticky bottom-0 -mx-6 -mb-6 flex flex-col gap-2 border-t border-brand-line bg-brand-surface px-6 py-4">
            {detalle.estado === "LISTO" && (
              <Button
                variant="orange"
                className="min-h-12 w-full text-base"
                onClick={() => marcarEntregado(detalle.id)}
                disabled={idsEnVuelo.has(detalle.id)}
              >
                {idsEnVuelo.has(detalle.id) ? <Spinner size="sm" /> : <CheckCircle2 className="h-4 w-4" />}
                Marcar entregado
              </Button>
            )}
            <Button variant="outline" className="min-h-12 w-full border-2 text-base" onClick={() => setDetalle(null)}>
              Volver a los pedidos
            </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
