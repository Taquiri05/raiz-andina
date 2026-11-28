import { useEffect, useRef, useState } from "react";
import { Link, useOutletContext, useSearchParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, ChefHat, ChevronRight, ClipboardList, CreditCard, ReceiptText, Search, ShoppingBag } from "lucide-react";
import { adminService } from "@/services/adminService";
import { pedidoService } from "@/services/pedidoService";
import { ReembolsarPago } from "@/components/admin/ReembolsarPago";
import { DevolucionManual } from "@/components/admin/DevolucionManual";
import { getErrorMessage } from "@/services/api";
import { ESTADOS_PEDIDO_CLIENTE, ESTADOS_PAGO, METODOS_PAGO, MODALIDAD_LABELS } from "@/utils/constants";
import { formatearPrecio, formatearDateTime } from "@/utils/formatters";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { PanelTitulo } from "@/components/admin/PanelTitulo";
import { formatearTelefono } from "@/utils/peru";
import { Paginador } from "@/components/admin/Paginador";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { Badge } from "@/components/ui/Badge";
import { LoadingPage, Alert, EmptyState, Spinner } from "@/components/ui/Spinner";
import { formatearNombre } from "@/utils/nombres";
import { normalizarTexto } from "@/utils/busqueda";
import "./sede-pedidos.css";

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
  const [detalleId, setDetalleId] = useState(null);
  const [busqueda, setBusqueda] = useState("");
  const [parametros, setParametros] = useSearchParams();
  const [cargandoDetalle, setCargandoDetalle] = useState(false);
  const solicitudDetalle = useRef(0);
  const solicitudLista = useRef(0);
  const panelDetalle = useRef(null);
  const botonDetalle = useRef(null);
  const [idsEnVuelo, setIdsEnVuelo] = useState(new Set());
  const filtroPorDevolver = filtros.estado === "CANCELADO" && filtros.estado_pago === "CONFIRMADO";

  const cargar = async () => {
    const solicitud = ++solicitudLista.current;
    setLoading(true);
    setError("");
    try {
      const params = { sede_id: sedeId, page: pagina, page_size: TAMANO_PAGINA };
      if (filtros.estado) params.estado = filtros.estado;
      if (filtros.estado_pago) params.estado_pago = filtros.estado_pago;
      if (filtros.fecha_desde) params.fecha_desde = filtros.fecha_desde;
      if (filtros.fecha_hasta) params.fecha_hasta = filtros.fecha_hasta;
      const datos = await adminService.listarPedidos(params);
      if (solicitud !== solicitudLista.current) return;
      if (datos.items.length === 0 && datos.total > 0 && pagina > 1) {
        // La página pedida quedó vacía (p. ej. se entregó el último de ella).
        setPagina(datos.pages);
        return;
      }
      setResultado(datos);
    } catch (err) {
      if (solicitud === solicitudLista.current) setError(getErrorMessage(err));
    } finally {
      if (solicitud === solicitudLista.current) setLoading(false);
    }
  };

  useEffect(() => {
    if (sedeId) cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sedeId, filtros, pagina]);

  const verDetalle = async (pedidoId) => {
    const solicitud = ++solicitudDetalle.current;
    setDetalleId(pedidoId);
    setDetalle(null);
    setCargandoDetalle(true);
    try {
      const datos = await adminService.obtenerPedido(pedidoId);
      if (solicitud !== solicitudDetalle.current) return;
      if (datos.sede_id != null && datos.sede_id !== sedeId) {
        cerrarDetalle();
        setError("El pedido no pertenece a la sede seleccionada.");
        return;
      }
      setDetalle(datos);
    } catch (err) {
      if (solicitud === solicitudDetalle.current) {
        cerrarDetalle();
        setError(getErrorMessage(err));
      }
    } finally {
      if (solicitud === solicitudDetalle.current) setCargandoDetalle(false);
    }
  };

  const cerrarDetalle = () => {
    solicitudDetalle.current += 1;
    setDetalleId(null);
    setDetalle(null);
    setCargandoDetalle(false);
  };

  const volverALista = () => {
    cerrarDetalle();
    botonDetalle.current?.focus();
  };

  useEffect(() => {
    cerrarDetalle();
    botonDetalle.current = null;
    setBusqueda("");
  }, [sedeId]);

  useEffect(() => {
    if (detalleId == null || !window.matchMedia("(max-width: 73.99rem)").matches) return;
    const panel = panelDetalle.current;
    panel?.focus({ preventScroll: true });
    panel?.scrollIntoView({ block: "start" });
  }, [detalleId]);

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
    const seleccionAlEntregar = solicitudDetalle.current;
    setIdsEnVuelo((prev) => new Set(prev).add(pedidoId));
    try {
      await pedidoService.cambiarEstado(pedidoId, "ENTREGADO");
      if (detalleId === pedidoId && solicitudDetalle.current === seleccionAlEntregar) cerrarDetalle();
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

  const consulta = normalizarTexto(busqueda);
  const visibles = pedidos.filter((pedido) =>
    normalizarTexto(pedido.codigo).includes(consulta) || normalizarTexto(nombreCliente(pedido)).includes(consulta)
  );
  const contacto = detalle ? [
    formatearTelefono(detalle.invitado_telefono || detalle.usuario?.telefono),
    detalle.invitado_email || detalle.usuario?.email,
  ].filter(Boolean).join(" · ") : "";
  const resumen = [
    { titulo: "Pedidos con estos filtros", valor: resultado.total, Icono: ClipboardList },
    { titulo: "Entregados en esta página", valor: pedidos.filter((pedido) => pedido.estado === "ENTREGADO").length, Icono: CheckCircle2 },
    { titulo: "En preparación en esta página", valor: pedidos.filter((pedido) => pedido.estado === "EN_PREPARACION").length, Icono: ChefHat },
  ];

  return (
    <div className="sede-pedidos">
      <PanelTitulo titulo="Pedidos de la sede" className="sede-pedidos-titulo">
        Sigue cada pedido, revisa el pago y márcalo como entregado cuando salga de cocina.
      </PanelTitulo>
      {!loading && !error && (
        <ul className="sede-pedidos-resumen" aria-label="Resumen de pedidos">
          {resumen.map(({ titulo, valor, Icono }) => (
            <li key={titulo}>
              <span className="sede-pedidos-icono"><Icono aria-hidden="true" /></span>
              <div><span>{titulo}</span><strong>{valor}</strong></div>
            </li>
          ))}
        </ul>
      )}

      <div className="sede-pedidos-filtros">
        <Select
          aria-label="Filtrar por estado del pedido"
          value={filtros.estado}
          onChange={(e) => cambiarFiltros((f) => ({ ...f, estado: e.target.value }))}
        >
          <option value="">Todos los estados</option>
          {ESTADOS_FILTRO.map((e) => <option key={e} value={e}>{etiquetaEstado(e)}</option>)}
        </Select>
        <Select
          aria-label="Filtrar por estado de pago"
          value={filtros.estado_pago}
          onChange={(e) => cambiarFiltros((f) => ({ ...f, estado_pago: e.target.value }))}
        >
          <option value="">Todo pago</option>
          {ESTADOS_PAGO_FILTRO.map((e) => <option key={e} value={e}>{ESTADOS_PAGO[e]?.label || e}</option>)}
        </Select>
        <label className="sede-pedidos-fecha">
          Desde
          <input type="date" value={filtros.fecha_desde} onChange={(e) => cambiarFiltros((f) => ({ ...f, fecha_desde: e.target.value }))} />
        </label>
        <label className="sede-pedidos-fecha">
          Hasta
          <input type="date" value={filtros.fecha_hasta} onChange={(e) => cambiarFiltros((f) => ({ ...f, fecha_hasta: e.target.value }))} />
        </label>
        <label className="sede-productos-busqueda sede-pedidos-busqueda">
          <span className="sr-only">Buscar por código o cliente en esta página</span>
          <Search aria-hidden="true" />
          <input type="search" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Buscar en esta página…" />
        </label>
        <label className="sede-pedidos-pendientes">
          <input
            type="checkbox"
            data-filtro-por-devolver
            checked={filtroPorDevolver}
            onChange={() => cambiarFiltros((f) => filtroPorDevolver
              ? { ...f, estado: "", estado_pago: "" }
              : { ...f, estado: "CANCELADO", estado_pago: "CONFIRMADO" })}
          />
          Mostrar pagados y cancelados
        </label>
      </div>

      {error && <Alert variant="error" className="mb-4">{error}</Alert>}

      <div className="sede-pedidos-grilla">
        <section className="sede-pedidos-lista" aria-label="Lista de pedidos">
          {loading ? (
            <LoadingPage message="Cargando pedidos..." />
          ) : pedidos.length === 0 ? (
            <EmptyState icon={ClipboardList} title="No hay pedidos con estos filtros" description="Prueba con otro estado o amplía el rango de fechas." />
          ) : visibles.length === 0 ? (
            <p className="sede-pedidos-panel" role="status">No hay coincidencias en esta página.</p>
          ) : (
            visibles.map((pedido) => (
              <article key={pedido.id} className="sede-pedidos-fila" data-codigo={pedido.codigo} data-seleccionado={detalleId === pedido.id}>
                <span className="sede-pedidos-icono" aria-hidden="true"><ShoppingBag /></span>
                <div className="sede-pedidos-fila-datos">
                  <h3>{pedido.codigo}</h3>
                  <p>{nombreCliente(pedido)}</p>
                  <p>{MODALIDAD_LABELS[pedido.modalidad] || pedido.modalidad} · {formatearDateTime(pedido.created_at)}</p>
                </div>
                <div className="sede-pedidos-fila-importes">
                  <Badge className={ESTADOS_PEDIDO_CLIENTE[pedido.estado]?.color}>{etiquetaEstado(pedido.estado)}</Badge>
                  <Badge variant={ESTADOS_PAGO[pedido.estado_pago]?.variant}>{ESTADOS_PAGO[pedido.estado_pago]?.label || pedido.estado_pago}</Badge>
                  <strong>{formatearPrecio(pedido.total)}</strong>
                </div>
                <div className="sede-pedidos-fila-acciones">
                  <Button
                    variant="outline"
                    size="sm"
                    aria-controls="detalle-pedido-sede"
                    aria-expanded={detalleId === pedido.id}
                    onClick={(evento) => {
                      botonDetalle.current = evento.currentTarget;
                      verDetalle(pedido.id);
                    }}
                  >
                    Ver detalle <ChevronRight aria-hidden="true" />
                  </Button>
                  {pedido.estado === "LISTO" && (
                    <Button variant="orange" size="sm" onClick={() => marcarEntregado(pedido.id)} disabled={idsEnVuelo.has(pedido.id)}>
                      {idsEnVuelo.has(pedido.id) ? <Spinner size="sm" /> : <CheckCircle2 aria-hidden="true" />}
                      Marcar entregado
                    </Button>
                  )}
                </div>
              </article>
            ))
          )}
          {!loading && resultado.total > 0 && (
            <Paginador total={resultado.total} page={resultado.page} pages={resultado.pages} onChange={setPagina} etiqueta="pedidos" />
          )}
        </section>

        <section
          id="detalle-pedido-sede"
          className="sede-pedidos-panel sede-pedidos-detalle"
          data-abierto={detalleId != null}
          aria-label="Detalle del pedido"
          aria-busy={cargandoDetalle}
          tabIndex={-1}
          ref={panelDetalle}
        >
          {cargandoDetalle ? (
            <p className="sede-pedidos-cargando" role="status"><Spinner size="sm" /> Cargando detalle…</p>
          ) : !detalle ? (
            <EmptyState icon={ShoppingBag} title="Elige un pedido" description="Revisa sus platillos, el pago y el historial de estados." />
          ) : (
            <>
              <div className="sede-pedidos-detalle-cabecera">
                <span className="sede-pedidos-icono"><ShoppingBag aria-hidden="true" /></span>
                <div>
                  <h3>{detalle.codigo}</h3>
                  <p>{nombreCliente(detalle)} · {MODALIDAD_LABELS[detalle.modalidad] || detalle.modalidad}</p>
                  <p>{formatearDateTime(detalle.created_at)}</p>
                </div>
                <Badge className={ESTADOS_PEDIDO_CLIENTE[detalle.estado]?.color}>{etiquetaEstado(detalle.estado)}</Badge>
              </div>
              <div className="sede-pedidos-detalle-cuerpo">
                <section className="sede-pedidos-bloque" aria-label="Ítems y total">
                  <h4><ShoppingBag aria-hidden="true" /> Platillos del pedido</h4>
                  <ul>
                    {(detalle.items || []).map((item) => (
                      <li key={item.id}>
                        <span>{item.cantidad} × {item.nombre_producto}{item.nota && <small>{item.nota}</small>}</span>
                        <strong>{formatearPrecio(item.subtotal)}</strong>
                      </li>
                    ))}
                  </ul>
                  <div className="sede-pedidos-total"><span>Total</span><strong>{formatearPrecio(detalle.total)}</strong></div>
                </section>

                <section className="sede-pedidos-bloque sede-pedidos-pago" aria-label="Pago">
                  <h4><CreditCard aria-hidden="true" /> Pago</h4>
                  <Badge variant={ESTADOS_PAGO[detalle.estado_pago]?.variant}>{ESTADOS_PAGO[detalle.estado_pago]?.label || detalle.estado_pago}</Badge>
                  {detalle.pago?.metodo && <p>Método: {METODOS_PAGO[detalle.pago.metodo] || detalle.pago.metodo}</p>}
                  <DevolucionManual pedido={detalle} onRegistrada={() => { verDetalle(detalle.id); cargar(); }} />
                  <ReembolsarPago pedido={detalle} onReembolsado={() => { verDetalle(detalle.id); cargar(); }} />
                </section>
              </div>

              {(contacto || detalle.direccion_entrega) && (
                <section className="sede-pedidos-contacto" aria-label="Cliente">
                  <h4>Contacto del cliente</h4>
                  {contacto && <p>{contacto}</p>}
                  {detalle.direccion_entrega && <p>{detalle.direccion_entrega}</p>}
                </section>
              )}

              <details className="sede-pedidos-historial">
                <summary>Historial de estados</summary>
                <ul>
                  {(detalle.historial_estados || []).map((evento) => (
                    <li key={evento.id}>
                      <strong>{textoCambioEstado(evento)}</strong>
                      <span>{formatearFechaHora12(evento.created_at)}</span>
                    </li>
                  ))}
                </ul>
              </details>

              <div className="sede-pedidos-detalle-acciones">
                {detalle.pago && ["CONFIRMADO", "REEMBOLSADO"].includes(detalle.pago.estado) && detalle.modalidad !== "EN_MESA" && (
                  <Link className="sede-pedidos-comprobante" to={`/pedido/${encodeURIComponent(detalle.codigo)}/comprobante`}>
                    <ReceiptText aria-hidden="true" /> Ver comprobante
                  </Link>
                )}
                {detalle.estado === "LISTO" && (
                  <Button variant="orange" onClick={() => marcarEntregado(detalle.id)} disabled={idsEnVuelo.has(detalle.id)}>
                    {idsEnVuelo.has(detalle.id) ? <Spinner size="sm" /> : <CheckCircle2 aria-hidden="true" />}
                    Marcar entregado
                  </Button>
                )}
                <Button variant="outline" onClick={volverALista}><ArrowLeft aria-hidden="true" /> Volver a los pedidos</Button>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
