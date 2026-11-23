"""Consultas SQLAlchemy de solo lectura para Reportes."""
from datetime import date
from typing import Any

from sqlalchemy import and_, or_

from app.models.detalle_pedido import DetallePedido
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.reserva import Reserva
from app.models.sede import Sede
from app.modules.reportes.domain.dashboard import ESTADO_RESERVA_CANCELADA
from app.modules.reportes.domain.ventas import FilaConsultaVentas, RangoVentas


class RepositorioReportesSqlAlchemy:
    """Implementa el puerto sin confirmar ni modificar nada."""

    def __init__(self, session: Any) -> None:
        self._session = session

    def contar_reservas_del_dia(self, fecha: date, sede_id: int | None) -> int:
        consulta = self._session.query(Reserva).filter(
            Reserva.fecha == fecha, Reserva.estado != ESTADO_RESERVA_CANCELADA
        )
        if sede_id is not None:
            consulta = consulta.filter(Reserva.sede_id == sede_id)
        return consulta.count()

    def filas_ventas(self, rango: RangoVentas, sede_id: int | None) -> list[FilaConsultaVentas]:
        """Una fuente plana: conserva pagos previos al rango para hallar el primero válido."""
        consulta = (
            self._session.query(
                Pedido.id.label("pedido_id"),
                Pedido.estado.label("pedido_estado"),
                Pedido.estado_cambiado_at.label("pedido_estado_cambiado_at"),
                Pedido.modalidad.label("pedido_modalidad"),
                Sede.id.label("sede_id"), Sede.nombre.label("sede_nombre"), Sede.activa.label("sede_activa"),
                Pago.id.label("pago_id"), Pago.estado.label("pago_estado"), Pago.metodo.label("pago_metodo"),
                Pago.monto.label("pago_monto"), Pago.confirmado_at.label("pago_confirmado_at"),
                Pago.reembolsado_at.label("pago_reembolsado_at"),
                Pago.por_devolver_alertado_at.label("pago_por_devolver_alertado_at"),
                DetallePedido.id.label("detalle_id"), DetallePedido.producto_id.label("producto_id"),
                DetallePedido.nombre_producto.label("producto_nombre"),
                DetallePedido.cantidad.label("producto_cantidad"),
                DetallePedido.precio_unitario.label("producto_precio_unitario"),
            )
            .join(Sede, Sede.id == Pedido.sede_id)
            .outerjoin(Pago, Pago.pedido_id == Pedido.id)
            .outerjoin(DetallePedido, DetallePedido.pedido_id == Pedido.id)
            .filter(
                or_(
                    Pago.confirmado_at < rango.fin_exclusivo,
                    and_(Pago.reembolsado_at >= rango.inicio, Pago.reembolsado_at < rango.fin_exclusivo),
                    and_(
                        Pedido.estado == "CANCELADO",
                        Pedido.estado_cambiado_at >= rango.inicio,
                        Pedido.estado_cambiado_at < rango.fin_exclusivo,
                    ),
                )
            )
        )
        if sede_id is not None:
            consulta = consulta.filter(Pedido.sede_id == sede_id)
        return [FilaConsultaVentas(**fila._asdict()) for fila in consulta.order_by(Pago.confirmado_at, Pago.id).all()]
