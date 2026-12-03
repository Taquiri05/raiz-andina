"""Repositorios SQLAlchemy del módulo Pagos."""
from typing import Any

from sqlalchemy import select

from app.models.pago import Pago
from app.models.pedido import Pedido


class SqlAlchemyRepositorioPagos:
    """Traduce el puerto de aplicación al modelo ORM heredado.

    El bloqueo se hace aquí, fuera del caso de uso, para que la carrera entre
    webhook y conciliación quede resuelta en la misma frontera técnica que la
    transacción.
    """

    def __init__(self, session: Any) -> None:
        self._session = session

    def obtener_por_externo_para_actualizar(self, payment_id: str) -> Pago | None:
        return (
            Pago.query.filter_by(mp_payment_id=str(payment_id))
            .with_for_update()
            .first()
        )

    def obtener_por_id_para_actualizar(self, pago_id: int) -> Pago | None:
        return self._session.query(Pago).filter_by(id=pago_id).with_for_update().first()

    def bloquear_estado_pedido(self, pedido_id: int) -> str | None:
        """`SELECT ... FOR UPDATE` del pedido (orden pago -> pedido); devuelve su estado actual."""
        return self._session.execute(
            select(Pedido.estado).where(Pedido.id == pedido_id).with_for_update()
        ).scalar_one_or_none()
