"""UoW SQLAlchemy para los casos de uso completos de Pagos."""
from typing import Any

from app.core.application import EventPublisher
from app.modules.inventario.infrastructure.repositories import SqlAlchemyOperacionesInventario

from .uow import SqlAlchemyPagosUnitOfWork
from .workflow_repositories import (
    SqlAlchemyRepositorioPagosOperativo,
    SqlAlchemyRepositorioPedidos,
    SqlAlchemyRepositorioUsuarios,
    SqlAlchemyRepositorioWebhooks,
)


class SqlAlchemyPagosOperativosUnitOfWork(SqlAlchemyPagosUnitOfWork):
    """Agrupa todos los repositorios de Pagos en una sola sesión."""

    def __init__(self, session: Any, event_publisher: EventPublisher, inventario: SqlAlchemyOperacionesInventario | None = None) -> None:
        super().__init__(session, event_publisher)
        self.pagos = SqlAlchemyRepositorioPagosOperativo(session)
        self.pedidos = SqlAlchemyRepositorioPedidos(session)
        self.usuarios = SqlAlchemyRepositorioUsuarios(session)
        self.webhooks = SqlAlchemyRepositorioWebhooks(session)
        self.inventario = inventario
