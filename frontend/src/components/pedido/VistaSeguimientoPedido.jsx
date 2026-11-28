import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Check, ChefHat, ClipboardList, Clock3, ConciergeBell, MapPin, Package, Phone, Radio, ReceiptText, RefreshCw, ShoppingBag, Star, Utensils, WifiOff } from "lucide-react";
import { BotonCopiarCodigo } from "@/components/pedido/BotonCopiarCodigo";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ImagenProducto } from "@/components/ui/ImagenProducto";
import { Alert, LoadingPage } from "@/components/ui/Spinner";
import { cartaService } from "@/services/cartaService";
import { sedeService } from "@/services/sedeService";
import { ESTADOS_PAGO, ESTADOS_PEDIDO_CLIENTE, MODALIDAD_LABELS, PASOS_SEGUIMIENTO_PEDIDO } from "@/utils/constants";
import { desglosePedido } from "@/utils/desglosePedido";
import { formatearHora12, formatearHorario12 } from "@/utils/fechaHora";
import { formatearPrecio } from "@/utils/formatters";
import { formatearTelefono } from "@/utils/peru";
import { estadoPedidoFinal } from "@/utils/seguimientoPedido";
import "../../pages/seguimiento-pedido.css";

const ICONOS_ETAPA = [ClipboardList, ChefHat, ConciergeBell, ShoppingBag];

function useDatosPublicos(sedeId, consultarPlatos) {
  const [sede, setSede] = useState(null);
  const [carta, setCarta] = useState(null);

  useEffect(() => {
    if (sedeId == null) return undefined;
    let vigente = true;
    sedeService.listar().then((sedes) => {
      if (vigente) setSede(sedes.find((item) => item.id === sedeId) ?? null);
    }).catch(() => {});
    return () => { vigente = false; };
  }, [sedeId]);

  useEffect(() => {
    if (sedeId == null || !consultarPlatos) return undefined;
    let vigente = true;
    cartaService.getCategorias(sedeId).then((categorias) => {
      if (!vigente) return;
      const platos = categorias.flatMap((categoria) => categoria.platillos ?? []);
      setCarta({ sedeId, imagenes: new Map(platos.map((plato) => [plato.id, plato.imagen_url])) });
    }).catch(() => {});
    return () => { vigente = false; };
  }, [sedeId, consultarPlatos]);

  return { sede: sede?.id === sedeId ? sede : null, imagenes: carta?.sedeId === sedeId ? carta?.imagenes : null };
}

function SiguientePaso({ estado, modalidad }) {
  const listo = modalidad === "RECOJO" ? "Puedes recogerlo en la sede mostrando tu código de pedido."
    : modalidad === "DELIVERY" ? "Tu pedido está listo para la entrega."
      : "Tu pedido está listo.";
  const mensajes = {
    RECIBIDO: "La sede recibió tu pedido. Aquí podrás ver cuándo empieza la preparación.",
    EN_PREPARACION: "Estamos preparando tus platillos. Aquí podrás ver cuándo estén listos.",
    LISTO: listo,
  };
  return mensajes[estado] && (
    <section className="seguimiento-panel seguimiento-siguiente" aria-labelledby="seguimiento-siguiente-titulo">
      <h2 id="seguimiento-siguiente-titulo"><Star aria-hidden="true" /> Qué sigue</h2>
      <p>{mensajes[estado]}</p>
    </section>
  );
}

function ResumenImportes({ pedido }) {
  const conDescuento = desglosePedido(pedido);
  const sinDescuento = [];
  if (pedido.subtotal != null) sinDescuento.push({ clave: "subtotal", etiqueta: "Subtotal", monto: pedido.subtotal });
  if (Number(pedido.costo_delivery) > 0) sinDescuento.push({ clave: "delivery", etiqueta: "Delivery", monto: pedido.costo_delivery });
  const filas = conDescuento ?? sinDescuento;

  return (
    <dl className="seguimiento-importes" data-desglose-pedido={conDescuento ? "" : undefined}>
      {filas.map((fila) => (
        <div key={fila.clave} data-desglose={fila.clave}>
          <dt>{fila.etiqueta}</dt>
          <dd>{fila.negativo ? "-" : ""}{formatearPrecio(fila.monto)}</dd>
        </div>
      ))}
      <div className="seguimiento-total"><dt>Total del pedido</dt><dd>{formatearPrecio(pedido.total)}</dd></div>
    </dl>
  );
}

function SedeDelPedido({ sede }) {
  const horario = formatearHorario12(sede.hora_apertura, sede.hora_cierre);
  const telefono = String(sede.telefono ?? "").replace(/[^\d+]/g, "");

  return (
    <section className="seguimiento-panel seguimiento-sede" aria-labelledby="seguimiento-sede-titulo">
      <h2 id="seguimiento-sede-titulo"><MapPin aria-hidden="true" /> {sede.nombre}</h2>
      {sede.direccion && <p>{sede.direccion}</p>}
      {horario && <p className="seguimiento-sede-horario"><Clock3 aria-hidden="true" /> <span><strong>Horario de atención</strong><br />{horario}</span></p>}
      {telefono && <a href={`tel:${telefono}`} className="seguimiento-telefono"><Phone aria-hidden="true" /> Contactar sede <span>{formatearTelefono(sede.telefono)}</span></a>}
    </section>
  );
}

/** Presentación común del seguimiento en vivo y de la consulta periódica de Takeaway. */
export function VistaSeguimientoPedido({ pedido, cargando, error, actualizadoEn, conectado = null, esperarPago = false, avisosPago, accionesPedido, onActualizar, destino }) {
  const { sede, imagenes } = useDatosPublicos(pedido?.sede_id, Boolean(pedido?.items.some((item) => item.producto_id != null)));
  const pasoActual = PASOS_SEGUIMIENTO_PEDIDO.indexOf(pedido?.estado);
  const estadoInfo = ESTADOS_PEDIDO_CLIENTE[pedido?.estado];
  const modalidad = MODALIDAD_LABELS[pedido?.modalidad];
  const pagoConfirmado = pedido?.estado_pago === "CONFIRMADO";
  const estadoPago = !pagoConfirmado && pedido?.ultimo_pago?.estado === "FALLIDO" ? "FALLIDO" : pedido?.estado_pago;
  const pagoInfo = ESTADOS_PAGO[estadoPago];
  const mostrarEtapas = pasoActual >= 0 && (!esperarPago || pagoConfirmado || pedido?.estado === "ENTREGADO");
  const finalizado = estadoPedidoFinal(pedido?.estado);
  const puedeVerComprobante = (pagoConfirmado || pedido?.estado_pago === "REEMBOLSADO") && pedido?.modalidad !== "EN_MESA";
  const estimado = Number(pedido?.tiempo_estimado_min);

  return (
    <div className="seguimiento-pedido">
      <header className="seguimiento-cabecera">
        <div className="seguimiento-ancho seguimiento-titulo">
          <ShoppingBag aria-hidden="true" />
          <h1>Seguimiento de <em>pedido</em></h1>
          <p>Consulta el estado y revisa el resumen de tu compra.</p>
          {pedido && !finalizado && (
            <span className="seguimiento-conexion" data-conectado={conectado === true} role="status">
              {conectado === null ? <Clock3 aria-hidden="true" /> : conectado ? <Radio aria-hidden="true" /> : <WifiOff aria-hidden="true" />}
              {conectado === null ? "Consulta automática" : conectado ? "En vivo" : "Reconectando…"}
            </span>
          )}
        </div>
      </header>

      {!pedido ? (
        cargando ? <LoadingPage message="Cargando tu pedido…" /> : (
          <div className="seguimiento-ancho seguimiento-error-inicial">
            <Alert variant="error">{error || "No pudimos mostrar el pedido."}</Alert>
            <div className="seguimiento-acciones">
              <Button type="button" onClick={onActualizar}>Reintentar</Button>
              <Link className="seguimiento-boton" to={destino}>Volver al menú</Link>
            </div>
          </div>
        )
      ) : (
        <div className="seguimiento-ancho seguimiento-grilla">
          <div className="seguimiento-columna">
            <section className="seguimiento-panel seguimiento-avance" aria-labelledby="seguimiento-avance-titulo">
              <div className="seguimiento-avance-cabecera">
                <h2 id="seguimiento-avance-titulo"><Package aria-hidden="true" /> Estado del pedido</h2>
                <span className="seguimiento-estado" data-estado={pedido.estado} role="status">{estadoInfo?.label || "Estado no disponible"}</span>
              </div>
              <div className="seguimiento-codigo">
                <div><span>Código de tu pedido</span><strong>{pedido.codigo}</strong></div>
                <BotonCopiarCodigo codigo={pedido.codigo} />
              </div>

              {mostrarEtapas ? (
                <ol className="seguimiento-etapas" aria-label="Etapas del pedido">
                  {PASOS_SEGUIMIENTO_PEDIDO.map((paso, indice) => {
                    const Icono = indice < pasoActual ? Check : ICONOS_ETAPA[indice];
                    return (
                      <li key={paso} data-alcanzado={indice <= pasoActual} aria-current={indice === pasoActual ? "step" : undefined}>
                        <span className="seguimiento-marcador" aria-hidden="true"><Icono /></span>
                        <span>{ESTADOS_PEDIDO_CLIENTE[paso].label}</span>
                      </li>
                    );
                  })}
                </ol>
              ) : esperarPago && pasoActual >= 0 && <p className="seguimiento-avance-mensaje">El avance de cocina aparecerá cuando se confirme el pago.</p>}

              <div className="seguimiento-meta">
                {actualizadoEn && <p><Clock3 aria-hidden="true" /> Actualizado a las <time dateTime={actualizadoEn.toISOString()}>{formatearHora12(actualizadoEn)}</time></p>}
                {!finalizado && Number.isFinite(estimado) && estimado > 0 && <p><ShoppingBag aria-hidden="true" /> Tiempo estimado <strong>{estimado} min</strong></p>}
              </div>
              {error && <Alert variant="error">{error}</Alert>}
            </section>

            <section className="seguimiento-panel" aria-labelledby="seguimiento-detalle-titulo">
              <h2 id="seguimiento-detalle-titulo"><Utensils aria-hidden="true" /> Detalle del pedido</h2>
              {pedido.items.length > 0 ? (
                <ul className="seguimiento-items">
                  {pedido.items.map((item, indice) => (
                    <li key={item.id ?? indice}>
                      <ImagenProducto className="seguimiento-foto" url={item.imagen_url || imagenes?.get(item.producto_id)} alt="" ancho={160} proporcion="4/3" forzarCover
                        fallback={<span className="seguimiento-foto-vacia" aria-hidden="true"><Utensils /></span>} />
                      <span className="seguimiento-cantidad">{item.cantidad}×</span>
                      <div className="seguimiento-item-nombre"><strong>{item.nombre_producto}</strong>{item.nota && <p>{item.nota}</p>}</div>
                      {item.subtotal != null && <strong className="seguimiento-item-precio">{formatearPrecio(item.subtotal)}</strong>}
                    </li>
                  ))}
                </ul>
              ) : <p className="seguimiento-avance-mensaje">El detalle de productos no está disponible.</p>}
            </section>

            {mostrarEtapas && <SiguientePaso estado={pedido.estado} modalidad={pedido.modalidad} />}
          </div>

          <aside className="seguimiento-columna" aria-label="Resumen y acciones del pedido">
            <section className="seguimiento-panel seguimiento-pago" aria-labelledby="seguimiento-pago-titulo">
              <h2 id="seguimiento-pago-titulo"><ReceiptText aria-hidden="true" /> Resumen del pedido</h2>
              {pagoInfo && <span role="status" className="seguimiento-pago-badge"><Badge variant={pagoInfo.variant}>{pagoInfo.label}</Badge></span>}
              {modalidad && <p className="seguimiento-modalidad"><ShoppingBag aria-hidden="true" /> {modalidad}</p>}
              {avisosPago}
              <ResumenImportes pedido={pedido} />
              <div className="seguimiento-acciones">
                {onActualizar && <Button type="button" className="seguimiento-actualizar" onClick={onActualizar} disabled={cargando}><RefreshCw aria-hidden="true" /> {cargando ? "Actualizando…" : "Actualizar estado"}</Button>}
                {puedeVerComprobante && <Link className="seguimiento-boton" to={`/pedido/${encodeURIComponent(pedido.codigo)}/comprobante`}><ReceiptText aria-hidden="true" /> Ver comprobante</Link>}
                {accionesPedido}
                <Link className="seguimiento-boton" to={destino}><ArrowRight aria-hidden="true" /> Hacer otro pedido</Link>
              </div>
            </section>
            {sede && <SedeDelPedido sede={sede} />}
          </aside>
        </div>
      )}
    </div>
  );
}
