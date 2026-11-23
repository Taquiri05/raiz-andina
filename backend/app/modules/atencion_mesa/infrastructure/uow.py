"""Unidad de trabajo SQLAlchemy de Atención en mesa."""
from typing import Any

from app.core.application import EventPublisher
from app.core.infrastructure.sqlalchemy import SqlAlchemyUnitOfWork

from .repositories import (
    CuentasSqlAlchemy,
    InventarioMesaAdaptador,
    MesasSqlAlchemy,
    PagosMesaSqlAlchemy,
    ParametrosSqlAlchemy,
    PedidosMesaSqlAlchemy,
    ReservasMesaSqlAlchemy,
)


class SqlAlchemyAtencionMesaUnitOfWork(SqlAlchemyUnitOfWork):
    """Todos los repositorios comparten la sesión y por tanto la transacción."""

    def __init__(
        self, session: Any, event_publisher: EventPublisher, operaciones_inventario: Any
    ) -> None:
        super().__init__(session, event_publisher)
        self.mesas = MesasSqlAlchemy(session)
        self.cuentas = CuentasSqlAlchemy(session)
        self.reservas = ReservasMesaSqlAlchemy(session)
        self.pedidos = PedidosMesaSqlAlchemy(session)
        self.inventario = InventarioMesaAdaptador(session, operaciones_inventario)
        self.pagos = PagosMesaSqlAlchemy(session)
        self.parametros = ParametrosSqlAlchemy()
