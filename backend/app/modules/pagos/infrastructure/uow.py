"""Unidad de trabajo SQLAlchemy específica de Pagos."""
from typing import Any

from app.core.application import EventPublisher
from app.core.infrastructure.sqlalchemy import SqlAlchemyUnitOfWork

from .repositories import SqlAlchemyRepositorioPagos


class SqlAlchemyPagosUnitOfWork(SqlAlchemyUnitOfWork):
    """UoW con todos los repositorios que necesita Pagos.

    Hereda el comportamiento transversal: una sola confirmación y despacho
    de eventos únicamente después de que SQLAlchemy confirma la sesión.
    """

    def __init__(self, session: Any, event_publisher: EventPublisher) -> None:
        super().__init__(session, event_publisher)
        self.pagos = SqlAlchemyRepositorioPagos(session)
