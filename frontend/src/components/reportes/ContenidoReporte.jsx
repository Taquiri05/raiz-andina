import { BarChart3, CircleX, ClipboardList, Info, RotateCcw, ShoppingBag, ShoppingCart, Ticket, TrendingUp } from "lucide-react";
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
  const mostrarSedes = puedeCambiarSede && !sedeId && Array.isArray(datos.por_sede);
  const actualizacion = formatearFechaHora12(datos.generado_en);
  const rango = `${fechaPeru(datos.rango.desde)} al ${fechaPeru(datos.rango.hasta)}`;
  return (
    <div className="reporte-contenido" aria-busy={cargando}>
      <div className="reporte-metricas" data-testid="resumen-ventas">
        <TarjetaMetrica icono={ShoppingCart} principal tono="terracota" etiqueta="Ventas netas" valor={dinero(resumen.ventas_netas)} comparacion={comparacion?.ventas_netas} />
        <TarjetaMetrica icono={puedeCambiarSede ? ShoppingBag : ClipboardList} tono="verde" etiqueta="Ventas" valor={resumen.cantidad_ventas} descripcion="Pedidos con primer pago válido" comparacion={comparacion?.cantidad_ventas} />
        <TarjetaMetrica icono={Ticket} tono="azul" etiqueta="Ticket promedio" valor={dinero(resumen.ticket_promedio)} comparacion={comparacion?.ticket_promedio} />
        <TarjetaMetrica icono={RotateCcw} tono="violeta" etiqueta="Reembolsos" valor={dinero(resumen.reembolsos.monto)} descripcion={resumen.reembolsos.cantidad + " pagos reembolsados"} comparacion={comparacion?.reembolsos} masEsMejor={false} />
        <TarjetaMetrica icono={CircleX} tono="rojo" etiqueta="Cancelados" valor={resumen.cancelados.cantidad} comparacion={comparacion?.cancelados} masEsMejor={false} />
      </div>
      {comparacion && (
        <p className="reporte-nota" data-periodo-anterior>
          Periodo anterior de igual duración: {fechaPeru(comparacion.periodo_anterior.desde)} al {fechaPeru(comparacion.periodo_anterior.hasta)}.
        </p>
      )}
      {resumen.cantidad_ventas === 0 ? (
        <div className="reporte-panel">
          <EmptyState icon={TrendingUp} title="No hay ventas en este periodo" description={puedeCambiarSede ? "Prueba otro periodo o sede para consultar las ventas." : "Selecciona otro periodo para consultar las ventas de esta sede."} />
        </div>
      ) : (
        <>
          <div className="reporte-destacado grid min-w-0 gap-[var(--reporte-espacio)]" data-con-sedes={mostrarSedes}>
            <section className="reporte-panel">
              <div className="reporte-panel-cabecera">
                <h3><BarChart3 aria-hidden="true" /> Ventas netas por día</h3>
                <p className="reporte-total">Total del periodo <strong>{dinero(resumen.ventas_netas)}</strong></p>
              </div>
              <GraficoVentasDia filas={datos.por_dia} alto={puedeCambiarSede ? 200 : undefined} />
            </section>
            {mostrarSedes && <VentasPorSede filas={datos.por_sede} />}
          </div>
          <div className="reporte-desgloses">
            {datos.por_hora && <VentasPorHora filas={datos.por_hora} />}
            {datos.por_modalidad && <VentasPorModalidad filas={datos.por_modalidad} />}
          </div>
          <div className="reporte-desgloses">
            <TablaProductos filas={datos.por_producto} orden={orden} onOrden={onOrden} cargando={cargando} />
            <TablaMetodos filas={datos.por_metodo} />
          </div>
        </>
      )}
      <footer className={puedeCambiarSede ? "reporte-nota reporte-pie" : "reporte-nota"}>
        {puedeCambiarSede ? (
          <>
            <Info aria-hidden="true" />
            <p><strong>Actualizado:</strong> {actualizacion}</p>
            <p><strong>Rango inclusivo:</strong> {rango}</p>
          </>
        ) : <p>Actualizado: {actualizacion} — Rango inclusivo: {rango}.</p>}
        <p>Las ventas y los productos se atribuyen al primer pago válido de cada pedido. Los reembolsos y cancelados se muestran como indicadores independientes.</p>
      </footer>
    </div>
  );
}
