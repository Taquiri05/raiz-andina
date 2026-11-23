"""Unidad de trabajo SQLAlchemy de Fidelización."""
from typing import Any

from app.core.application import EventPublisher
from app.core.infrastructure.sqlalchemy import SqlAlchemyUnitOfWork

from .repositories import (
    CatalogoSqlAlchemy,
    CuentasFidelizacionSqlAlchemy,
    CuponesSqlAlchemy,
    MovimientosPuntosSqlAlchemy,
    ParametrosFidelizacionSqlAlchemy,
    PedidosFidelizacionSqlAlchemy,
)


class SqlAlchemyFidelizacionUnitOfWork(SqlAlchemyUnitOfWork):
    """Todos los repositorios comparten sesión y, por tanto, transacción."""

    def __init__(self, session: Any, event_publisher: EventPublisher) -> None:
        super().__init__(session, event_publisher)
        self.cuentas = CuentasFidelizacionSqlAlchemy(session)
        self.movimientos = MovimientosPuntosSqlAlchemy(session)
        self.catalogo = CatalogoSqlAlchemy(session)
        self.cupones = CuponesSqlAlchemy(session)
        self.pedidos = PedidosFidelizacionSqlAlchemy(session)
        self.parametros = ParametrosFidelizacionSqlAlchemy(session)
