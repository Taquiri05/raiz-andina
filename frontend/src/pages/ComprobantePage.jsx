import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Download, Receipt, ShoppingBag, Store } from "lucide-react";
import { comprobanteService } from "@/services/comprobanteService";
import { pagoService } from "@/services/pagoService";
import { obtenerTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Alert, LoadingPage } from "@/components/ui/Spinner";
import "./comprobante-pedido.css";

const NO_DISPONIBLE =
  "No hay comprobante disponible para este pedido. Solo los pedidos con pago en línea confirmado " +
  "tienen comprobante. Si pagaste como invitado, ábrelo en el mismo navegador donde hiciste el pedido.";


function EncabezadoComprobante({ reembolsado }) {
  return (
    <header className="comprobante-cabecera">
      <div className="comprobante-ancho comprobante-titulo">
        <span className="comprobante-sello"><Receipt aria-hidden="true" /></span>
        <h1>Comprobante de pago</h1>
        {reembolsado && <Badge variant="danger" data-sello-reembolsado>REEMBOLSADO</Badge>}
      </div>
    </header>
  );
}

/** /pedido/:codigo/comprobante — Constancia interna de pago (HU-29, RF-PAG-05). */
export default function ComprobantePage() {
  const { codigo } = useParams();
  const [pedidoId, setPedidoId] = useState(null);
  const [comprobante, setComprobante] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [descargando, setDescargando] = useState(false);
  const token = obtenerTokenSeguimiento(codigo);

  useEffect(() => {
    let vigente = true;
    (async () => {
      try {
        const pedido = await pagoService.obtenerPorCodigo(codigo, token);
        const datos = await comprobanteService.obtener(pedido.id, token);
        if (!vigente) return;
        setPedidoId(pedido.id);
        setComprobante(datos);
      } catch (err) {
        if (vigente) setError(err?.response?.status === 404 ? NO_DISPONIBLE : getErrorMessage(err));
      } finally {
        if (vigente) setCargando(false);
      }
    })();
    return () => {
      vigente = false;
    };
  }, [codigo, token]);

  const descargar = useCallback(async () => {
    setDescargando(true);
    setError("");
    try {
      const blob = await comprobanteService.descargarPdf(pedidoId, token);
      const url = URL.createObjectURL(blob);
      const enlace = document.createElement("a");
      enlace.href = url;
      enlace.download = `comprobante-${comprobante.numero}.pdf`;
      document.body.appendChild(enlace);
      enlace.click();
      enlace.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err?.response?.status === 404 ? NO_DISPONIBLE : "No se pudo descargar el PDF. Inténtalo de nuevo.");
    } finally {
      setDescargando(false);
    }
  }, [pedidoId, token, comprobante]);

  if (cargando) return <LoadingPage message="Cargando tu comprobante..." />;

  const rutaSeguimiento = "/pedido/" + encodeURIComponent(codigo) + "/seguimiento";

  if (!comprobante) {
    return (
      <div className="comprobante-pagina" data-comprobante-no-disponible>
        <EncabezadoComprobante />
        <div className="comprobante-ancho comprobante-no-disponible">
          <Alert variant="error">{error || NO_DISPONIBLE}</Alert>
          <Link to={rutaSeguimiento} className="comprobante-volver">
            <ArrowLeft aria-hidden="true" /> Volver al seguimiento
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="comprobante-pagina" data-comprobante={comprobante.numero}>
      <EncabezadoComprobante reembolsado={comprobante.reembolsado} />

      <div className="comprobante-ancho comprobante-grilla">
        <div className="comprobante-columna">
          <section className="comprobante-panel" aria-labelledby="comprobante-datos">
            <h2 id="comprobante-datos"><Store aria-hidden="true" /> Datos del comprobante</h2>
            <dl className="comprobante-datos">
              <div className="comprobante-folio">
                <dt>Número</dt>
                <dd data-comprobante-numero>{comprobante.numero}</dd>
              </div>
              <div>
                <dt>Fecha de pago</dt>
                <dd><time className="comprobante-fecha" dateTime={comprobante.fecha_pago}>{formatearFechaHora12(comprobante.fecha_pago)}</time></dd>
              </div>
              <div><dt>Pedido</dt><dd>{comprobante.pedido_codigo}</dd></div>
              <div><dt>Sede</dt><dd>{comprobante.sede.nombre}</dd></div>
              <div><dt>Dirección</dt><dd>{comprobante.sede.direccion}</dd></div>
              <div><dt>Modalidad</dt><dd>{comprobante.modalidad}</dd></div>
              <div><dt>Método de pago</dt><dd>{comprobante.metodo_pago}</dd></div>
              {comprobante.reembolsado && comprobante.fecha_reembolso && (
                <div>
                  <dt>Fecha de reembolso</dt>
                  <dd><time className="comprobante-fecha" dateTime={comprobante.fecha_reembolso}>{formatearFechaHora12(comprobante.fecha_reembolso)}</time></dd>
                </div>
              )}
            </dl>
          </section>

          <section className="comprobante-panel" aria-labelledby="comprobante-detalle">
            <h2 id="comprobante-detalle"><ShoppingBag aria-hidden="true" /> Detalle del pedido</h2>
            <table className="comprobante-lineas" role="table" aria-labelledby="comprobante-detalle">
              <thead role="rowgroup">
                <tr role="row">
                  <th scope="col" role="columnheader">Producto</th>
                  <th scope="col" role="columnheader">Cantidad</th>
                  <th scope="col" role="columnheader">Precio unitario</th>
                  <th scope="col" role="columnheader">Subtotal</th>
                </tr>
              </thead>
              <tbody role="rowgroup">
                {comprobante.lineas.map((linea, i) => (
                  <tr key={i} role="row">
                    <th scope="row" role="rowheader">{linea.producto}</th>
                    <td role="cell"><span className="comprobante-celda-etiqueta" aria-hidden="true">Cant.</span>{linea.cantidad}</td>
                    <td role="cell"><span className="comprobante-celda-etiqueta" aria-hidden="true">Precio unit.</span>{formatearPrecio(linea.precio_unitario)}</td>
                    <td role="cell"><span className="comprobante-celda-etiqueta" aria-hidden="true">Subtotal</span>{formatearPrecio(linea.subtotal)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </div>

        <aside className="comprobante-columna" aria-label="Totales y descarga">
          <section className="comprobante-panel" aria-labelledby="comprobante-importes">
            <h2 id="comprobante-importes"><Receipt aria-hidden="true" /> Resumen del pago</h2>
            <dl className="comprobante-importes">
              <div><dt>Subtotal</dt><dd>{formatearPrecio(comprobante.subtotal)}</dd></div>
              {comprobante.descuento > 0 && (
                <div><dt>Descuento</dt><dd>−{formatearPrecio(comprobante.descuento)}</dd></div>
              )}
              {comprobante.costo_delivery > 0 && (
                <div><dt>Delivery</dt><dd>{formatearPrecio(comprobante.costo_delivery)}</dd></div>
              )}
              <div className="comprobante-total"><dt>Total</dt><dd>{formatearPrecio(comprobante.total)}</dd></div>
            </dl>

            {comprobante.pendiente_devolucion && (
              <Alert variant="warning" className="comprobante-aviso" data-comprobante-pendiente-devolucion>
                {comprobante.leyenda_devolucion}
              </Alert>
            )}
            <p className="comprobante-leyenda" data-comprobante-leyenda>{comprobante.leyenda}</p>
          </section>

          {error && <Alert variant="error">{error}</Alert>}
          <Button type="button" variant="orange" className="comprobante-descarga" disabled={descargando} onClick={descargar}>
            <Download aria-hidden="true" />
            {descargando ? "Preparando PDF..." : "Descargar PDF"}
          </Button>
          <Link to={rutaSeguimiento} className="comprobante-volver">
            <ArrowLeft aria-hidden="true" /> Volver al seguimiento
          </Link>
        </aside>
      </div>
    </div>
  );
}
