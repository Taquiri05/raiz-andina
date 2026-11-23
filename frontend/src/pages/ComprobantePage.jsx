import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Download, Receipt } from "lucide-react";
import { comprobanteService } from "@/services/comprobanteService";
import { pagoService } from "@/services/pagoService";
import { obtenerTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Alert, LoadingPage } from "@/components/ui/Spinner";

const NO_DISPONIBLE =
  "No hay comprobante disponible para este pedido. Solo los pedidos con pago en línea confirmado " +
  "tienen comprobante. Si pagaste como invitado, ábrelo en el mismo navegador donde hiciste el pedido.";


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

  if (!comprobante) {
    return (
      <div className="page-container max-w-lg mx-auto space-y-4" data-comprobante-no-disponible>
        <Alert variant="error">{error || NO_DISPONIBLE}</Alert>
        <Link
          to={"/pedido/" + encodeURIComponent(codigo) + "/seguimiento"}
          className="block text-center text-brand-orange underline"
        >
          Volver al seguimiento
        </Link>
      </div>
    );
  }

  return (
    <div className="page-container max-w-2xl mx-auto space-y-4" data-comprobante={comprobante.numero}>
      <Card>
        <CardHeader>
          <CardTitle className="flex flex-wrap items-center gap-2">
            <Receipt className="h-6 w-6 text-brand-orange" aria-hidden="true" />
            Comprobante de pago
            {comprobante.reembolsado && (
              <Badge variant="danger" data-sello-reembolsado>
                REEMBOLSADO
              </Badge>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <dl className="grid grid-cols-1 gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-brand-muted">Número</dt>
              <dd className="font-mono font-semibold" data-comprobante-numero>{comprobante.numero}</dd>
            </div>
            <div><dt className="text-brand-muted">Fecha de pago</dt><dd>{formatearFechaHora12(comprobante.fecha_pago)}</dd></div>
            <div><dt className="text-brand-muted">Sede</dt><dd>{comprobante.sede.nombre}</dd></div>
            <div><dt className="text-brand-muted">Dirección</dt><dd>{comprobante.sede.direccion}</dd></div>
            <div><dt className="text-brand-muted">Pedido</dt><dd>{comprobante.pedido_codigo}</dd></div>
            <div><dt className="text-brand-muted">Modalidad</dt><dd>{comprobante.modalidad}</dd></div>
            <div><dt className="text-brand-muted">Método de pago</dt><dd>{comprobante.metodo_pago}</dd></div>
            {comprobante.reembolsado && comprobante.fecha_reembolso && (
              <div><dt className="text-brand-muted">Fecha de reembolso</dt><dd>{formatearFechaHora12(comprobante.fecha_reembolso)}</dd></div>
            )}
          </dl>

          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-brand-muted">
                  <th className="py-2 pr-2">Producto</th>
                  <th className="py-2 px-2 text-center">Cant.</th>
                  <th className="py-2 px-2 text-right">P. unit.</th>
                  <th className="py-2 pl-2 text-right">Subtotal</th>
                </tr>
              </thead>
              <tbody>
                {comprobante.lineas.map((linea, i) => (
                  <tr key={i} className="border-b last:border-0">
                    <td className="py-2 pr-2">{linea.producto}</td>
                    <td className="py-2 px-2 text-center">{linea.cantidad}</td>
                    <td className="py-2 px-2 text-right">{formatearPrecio(linea.precio_unitario)}</td>
                    <td className="py-2 pl-2 text-right">{formatearPrecio(linea.subtotal)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-1 text-sm text-right">
            <p>Subtotal: {formatearPrecio(comprobante.subtotal)}</p>
            {comprobante.descuento > 0 && <p>Descuento: -{formatearPrecio(comprobante.descuento)}</p>}
            {comprobante.costo_delivery > 0 && <p>Delivery: {formatearPrecio(comprobante.costo_delivery)}</p>}
            <p className="text-base font-bold text-brand-brick">Total: {formatearPrecio(comprobante.total)}</p>
          </div>

          {comprobante.pendiente_devolucion && (
            <Alert variant="warning" data-comprobante-pendiente-devolucion>
              {comprobante.leyenda_devolucion}
            </Alert>
          )}
          <p className="text-xs italic text-brand-muted" data-comprobante-leyenda>{comprobante.leyenda}</p>
          {error && <Alert variant="error">{error}</Alert>}
          <Button type="button" variant="orange" className="w-full sm:w-auto" disabled={descargando} onClick={descargar}>
            <Download className="mr-2 h-4 w-4" aria-hidden="true" />
            {descargando ? "Preparando PDF..." : "Descargar PDF"}
          </Button>
        </CardContent>
      </Card>
      <Link
        to={"/pedido/" + encodeURIComponent(codigo) + "/seguimiento"}
        className="block text-center text-brand-orange underline"
      >
        Volver al seguimiento
      </Link>
    </div>
  );
}
