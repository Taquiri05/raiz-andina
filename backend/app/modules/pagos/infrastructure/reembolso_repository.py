"""Repositorio SQLAlchemy del reembolso (HU-30). Los bloqueos leen columnas, no entidades del ORM, para no
quedarse con valores viejos del mapa de identidad de la sesión."""
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update

from app.models.pago import Pago
from app.models.pedido import Pedido


class SqlAlchemyRepositorioReembolsos:
    def __init__(self, session: Any) -> None:
        self._session = session

    @contextmanager
    def transaccion(self):
        # Cierra la lectura implícita previa: la transacción nueva empieza limpia y con el bloqueo del pago.
        if self._session().in_transaction():
            self._session.commit()
        with self._session.begin():
            yield

    def bloquear_pago(self, pago_id: int) -> dict[str, Any] | None:
        fila = self._session.execute(
            select(
                Pago.id, Pago.pedido_id, Pago.estado, Pago.canal, Pago.metodo, Pago.monto, Pago.mp_payment_id
            ).where(Pago.id == pago_id).with_for_update()
        ).first()
        return None if fila is None else dict(fila._mapping)

    def bloquear_pedido(self, pedido_id: int) -> dict[str, Any] | None:
        fila = self._session.execute(
            select(Pedido.id, Pedido.codigo, Pedido.sede_id, Pedido.estado, Pedido.modalidad)
            .where(Pedido.id == pedido_id).with_for_update()
        ).first()
        return None if fila is None else dict(fila._mapping)

    def sede_del_pago(self, pago_id: int) -> int | None:
        return self._session.execute(
            select(Pedido.sede_id).join(Pago, Pago.pedido_id == Pedido.id).where(Pago.id == pago_id)
        ).scalar_one_or_none()

    def marcar_reembolsado(self, pago_id: int, reembolso_id: str, instante: datetime, usuario_id: int | None) -> None:
        self._session.execute(
            update(Pago).where(Pago.id == pago_id).values(
                estado="REEMBOLSADO", mp_refund_id=reembolso_id, reembolsado_at=instante, reembolsado_por=usuario_id,
            )
        )

    def marcar_pedido_reembolsado(self, pedido_id: int) -> None:
        self._session.execute(update(Pedido).where(Pedido.id == pedido_id).values(estado_pago="REEMBOLSADO"))

    # --- V18: pago tardío, reintentos, alerta única y anulación en origen -------------------------------------
    def datos_pago(self, pago_id: int) -> dict[str, Any] | None:
        """Lectura SIN bloqueo del pago y de su pedido (para decidir antes de tomar los bloqueos)."""
        fila = self._session.execute(
            select(
                Pago.id, Pago.estado, Pago.canal, Pago.metodo, Pago.monto, Pago.mp_payment_id,
                Pago.reembolso_intentos, Pago.por_devolver_alertado_at, Pedido.id.label("pedido_id"),
                Pedido.codigo, Pedido.sede_id, Pedido.estado.label("pedido_estado"),
            ).join(Pedido, Pedido.id == Pago.pedido_id).where(Pago.id == pago_id)
        ).first()
        return None if fila is None else dict(fila._mapping)

    @contextmanager
    def _escritura_corta(self):
        if self._session().in_transaction():
            self._session.commit()
        with self._session.begin():
            yield

    def incrementar_intentos(self, pago_id: int) -> int:
        with self._escritura_corta():
            self._session.execute(
                update(Pago).where(Pago.id == pago_id).values(reembolso_intentos=Pago.reembolso_intentos + 1)
            )
            return self._session.execute(select(Pago.reembolso_intentos).where(Pago.id == pago_id)).scalar_one()

    def marcar_alerta_por_devolver(self, pago_id: int, instante: datetime) -> bool:
        """UPDATE condicional: solo UNA petición gana y avisa (idempotente entre réplicas y reintentos)."""
        with self._escritura_corta():
            resultado = self._session.execute(
                update(Pago).where(Pago.id == pago_id, Pago.por_devolver_alertado_at.is_(None))
                .values(por_devolver_alertado_at=instante)
            )
            return resultado.rowcount == 1

    def candidatos_reintento(self, max_intentos: int, confirmado_antes_de: datetime, limite: int) -> list[int]:
        """Pagos online confirmados de tarjeta o Yape sobre un pedido CANCELADO que aún no se devolvieron."""
        if self._session().in_transaction():
            self._session.commit()
        filas = self._session.execute(
            select(Pago.id).join(Pedido, Pedido.id == Pago.pedido_id)
            .where(
                Pago.canal == "ONLINE", Pago.estado == "CONFIRMADO", Pago.metodo.in_(("TARJETA", "YAPE")),
                Pedido.estado == "CANCELADO", Pedido.modalidad != "EN_MESA",
                Pago.reembolso_intentos < max_intentos, Pago.por_devolver_alertado_at.is_(None),
                Pago.confirmado_at <= confirmado_antes_de,
            ).order_by(Pago.id).limit(limite)
        ).scalars().all()
        self._session.rollback()
        return list(filas)

    def pagos_pendientes_de_pedido(self, pedido_id: int) -> list[dict[str, Any]]:
        """Pagos ONLINE PENDIENTE con id de Mercado Pago, sin bloquear (la anulación va tras el commit)."""
        filas = self._session.execute(
            select(Pago.id, Pago.mp_payment_id).where(
                Pago.pedido_id == pedido_id, Pago.canal == "ONLINE", Pago.estado == "PENDIENTE",
                Pago.mp_payment_id.isnot(None),
            ).order_by(Pago.id)
        ).all()
        self._session.rollback()
        return [dict(f._mapping) for f in filas]
