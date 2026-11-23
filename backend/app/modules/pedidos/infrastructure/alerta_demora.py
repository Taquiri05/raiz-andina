"""Persistencia SQLAlchemy y UoW de la alerta de pedido demorado."""
from datetime import datetime
from typing import Any

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.exc import IntegrityError

from app.core.application import EventPublisher
from app.core.domain.paginacion import Paginacion
from app.core.infrastructure.sqlalchemy import SqlAlchemyUnitOfWork
from app.models.parametro import Parametro
from app.models.pedido import Pedido
from app.models.pedido_alerta_demora import PedidoAlertaDemora
from app.modules.pedidos.domain.demora import (
    ESTADOS_ALERTABLES,
    PedidoEnCurso,
    normalizar_umbral,
)
from app.core.domain.tiempo import ahora_columna

CLAVE_UMBRAL = "pedido_alerta_min"


class RelojLocal:
    """Hora de pared naïve: la misma convención de `estado_cambiado_at`."""

    def now(self) -> datetime:
        return ahora_columna()


class SqlAlchemyRepositorioAlertasDemora:
    def __init__(self, session: Any) -> None:
        self._session = session

    def pedidos_sin_alerta(self) -> list[PedidoEnCurso]:
        ya_alertado = exists().where(
            PedidoAlertaDemora.pedido_id == Pedido.id,
            PedidoAlertaDemora.estado == Pedido.estado,
        )
        filas = self._session.execute(
            select(
                Pedido.id,
                Pedido.codigo,
                Pedido.sede_id,
                Pedido.estado,
                Pedido.estado_cambiado_at,
                # En mesa la espera corre desde que se envía a cocina.
                func.coalesce(Pedido.pagado_at, Pedido.enviado_cocina_at),
            ).where(
                or_(
                    Pedido.estado_pago == "CONFIRMADO",
                    and_(Pedido.modalidad == "EN_MESA", Pedido.enviado_cocina_at.isnot(None)),
                ),
                Pedido.estado.in_(ESTADOS_ALERTABLES),
                ~ya_alertado,
            )
        ).all()
        return [PedidoEnCurso(*fila) for fila in filas]

    def umbral_minutos(self, sede_id: int) -> int:
        for alcance in (sede_id, None):
            valor = self._session.execute(
                select(Parametro.valor).where(
                    Parametro.clave == CLAVE_UMBRAL, Parametro.sede_id == alcance
                )
            ).scalar_one_or_none()
            if valor is not None:
                return normalizar_umbral(valor)
        return normalizar_umbral(None)

    def registrar_si_nueva(
        self, pedido: PedidoEnCurso, umbral_min: int, alertado_at: datetime
    ) -> bool:
        """El UNIQUE(pedido_id, estado) decide la carrera entre procesos."""
        try:
            with self._session.begin_nested():
                self._session.add(
                    PedidoAlertaDemora(
                        pedido_id=pedido.id,
                        sede_id=pedido.sede_id,
                        estado=pedido.estado,
                        umbral_min=umbral_min,
                        alertado_at=alertado_at,
                    )
                )
        except IntegrityError:
            return False
        return True

    def contar_en_rango(self, sede_id: int | None, desde: datetime, hasta: datetime) -> int:
        consulta = select(func.count(PedidoAlertaDemora.id)).where(
            PedidoAlertaDemora.alertado_at >= desde,
            PedidoAlertaDemora.alertado_at < hasta,
        )
        if sede_id is not None:
            consulta = consulta.where(PedidoAlertaDemora.sede_id == sede_id)
        return int(self._session.execute(consulta).scalar_one())

    def listar_en_rango(
        self,
        sede_id: int | None,
        desde: datetime,
        hasta: datetime,
        paginacion: Paginacion | None = None,
    ) -> list[dict[str, Any]]:
        consulta = (
            select(
                PedidoAlertaDemora.id,
                PedidoAlertaDemora.pedido_id,
                Pedido.codigo,
                PedidoAlertaDemora.sede_id,
                PedidoAlertaDemora.estado,
                PedidoAlertaDemora.umbral_min,
                PedidoAlertaDemora.alertado_at,
            )
            .join(Pedido, Pedido.id == PedidoAlertaDemora.pedido_id)
            .where(
                PedidoAlertaDemora.alertado_at >= desde,
                PedidoAlertaDemora.alertado_at < hasta,
            )
            .order_by(PedidoAlertaDemora.alertado_at.desc(), PedidoAlertaDemora.id.desc())
        )
        if sede_id is not None:
            consulta = consulta.where(PedidoAlertaDemora.sede_id == sede_id)
        if paginacion is not None:
            consulta = consulta.limit(paginacion.page_size).offset(paginacion.desplazamiento)
        return [
            {
                "id": fila.id,
                "pedido_id": fila.pedido_id,
                "codigo": fila.codigo,
                "sede_id": fila.sede_id,
                "estado": fila.estado,
                "umbral_min": fila.umbral_min,
                "alertado_at": fila.alertado_at.isoformat(),
            }
            for fila in self._session.execute(consulta).all()
        ]


class SqlAlchemyAlertasDemoraUnitOfWork(SqlAlchemyUnitOfWork):
    def __init__(self, session: Any, event_publisher: EventPublisher) -> None:
        super().__init__(session, event_publisher)
        self.alertas = SqlAlchemyRepositorioAlertasDemora(session)
