import { TrendingUp } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/Spinner";
import { GraficoVentasDia } from "@/components/reportes/GraficoVentasDia";
import { TarjetaMetrica } from "@/components/reportes/TarjetaMetrica";
import {
  TablaMetodos, TablaProductos, VentasPorHora, VentasPorModalidad, VentasPorSede,
} from "@/components/reportes/SeccionesReporte";
import { formatearFechaHora12 } from "@/utils/fechaHora";
import { dinero, fechaPeru } from "@/utils/reportesVentas";

/**
 * Tarjetas, gráfico y secciones del reporte de ventas. Sin ventas en el periodo muestra un estado vacío claro
 * (nunca un gráfico roto) y conserva las tarjetas. «Ventas por sede» solo aparece con el alcance global del Súper Admin.
 */
export function ContenidoReporte({ datos, cargando = false, sedeId = null, puedeCambiarSede = false, orden = "monto", onOrden = () => {} }) {
  const resumen = datos.resumen;
  const comparacion = datos.comparacion;
  return (
    <div className={`space-y-6 transition-opacity ${cargando ? "opacity-60" : ""}`} aria-busy={cargando}>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5" data-testid="resumen-ventas">
        <TarjetaMetrica etiqueta="Ventas netas" valor={dinero(resumen.ventas_netas)} comparacion={comparacion?.ventas_netas} />
        <TarjetaMetrica etiqueta="Ventas" valor={resumen.cantidad_ventas} descripcion="Pedidos con primer pago válido" comparacion={comparacion?.cantidad_ventas} />
        <TarjetaMetrica etiqueta="Ticket promedio" valor={dinero(resumen.ticket_promedio)} comparacion={comparacion?.ticket_promedio} />
        <TarjetaMetrica etiqueta="Reembolsos" valor={dinero(resumen.reembolsos.monto)} descripcion={resumen.reembolsos.cantidad + " pagos. Informativo, no resta de las ventas."} comparacion={comparacion?.reembolsos} masEsMejor={false} />
        <TarjetaMetrica etiqueta="Cancelados" valor={resumen.cancelados.cantidad} descripcion="Informativo, no resta de las ventas." comparacion={comparacion?.cancelados} masEsMejor={false} />
      </div>
      {comparacion && (
        <p className="text-base text-brand-muted" data-periodo-anterior>
          Periodo anterior de igual duración: {fechaPeru(comparacion.periodo_anterior.desde)} al {fechaPeru(comparacion.periodo_anterior.hasta)}.
        </p>
      )}
      {resumen.cantidad_ventas === 0 ? (
        <EmptyState icon={TrendingUp} title="No hay ventas en este periodo" description="Prueba otro periodo o sede para ver los reportes. Los reembolsos y cancelados se muestran arriba." />
      ) : (
        <>
          <Card className="min-w-0"><CardHeader><CardTitle>Ventas netas por día</CardTitle></CardHeader><CardContent className="min-w-0"><GraficoVentasDia filas={datos.por_dia} /></CardContent></Card>
          {Array.isArray(datos.por_sede) && !sedeId && puedeCambiarSede && <VentasPorSede filas={datos.por_sede} />}
          <div className="grid min-w-0 gap-6 xl:grid-cols-2">
            {datos.por_hora && <VentasPorHora filas={datos.por_hora} />}
            {datos.por_modalidad && <VentasPorModalidad filas={datos.por_modalidad} />}
          </div>
          <div className="grid min-w-0 gap-6 xl:grid-cols-2">
            <TablaProductos filas={datos.por_producto} orden={orden} onOrden={onOrden} cargando={cargando} />
            <TablaMetodos filas={datos.por_metodo} />
          </div>
        </>
      )}
      <p className="text-base text-brand-muted">Actualizado: {formatearFechaHora12(datos.generado_en)} — Rango inclusivo: {fechaPeru(datos.rango.desde)} al {fechaPeru(datos.rango.hasta)}.</p>
    </div>
  );
}
