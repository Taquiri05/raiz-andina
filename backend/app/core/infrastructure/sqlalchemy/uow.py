"""Unidad de trabajo SQLAlchemy para casos de uso migrados."""
import logging
from typing import Any

from app.core.application import AfterCommitEvents, EventPublisher
from app.core.domain import DomainEvent

logger = logging.getLogger(__name__)


class SqlAlchemyUnitOfWork:
    """Agrupa escrituras SQLAlchemy y eventos posteriores al commit.

    Recibe la sesión en vez de importar ``app.extensions.db``: así se puede
    probar sin Flask y todos los repositorios de un caso de uso comparten la
    misma transacción. ``commit`` es explícito; salir del contexto sin él
    revierte para evitar escrituras parciales.
    """

    def __init__(self, session: Any, event_publisher: EventPublisher) -> None:
        self._session = session
        self._event_publisher = event_publisher
        self.events = AfterCommitEvents()
        self._committed = False

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> bool:
        if exc_type is not None or not self._committed:
            self.rollback()
        return False

    def commit(self) -> None:
        """Confirma la sesión y después despacha los eventos acumulados."""
        self._session.commit()
        self._committed = True
        for event in self.events.drain():
            self._publicar_sin_revertir(event)

    def rollback(self) -> None:
        self._session.rollback()
        self.events.discard()

    def _publicar_sin_revertir(self, event: DomainEvent) -> None:
        try:
            self._event_publisher.publish(event)
        except Exception:
            # El commit ya sucedió: un consumidor secundario no puede cambiar
            # el resultado de negocio ni devolver un error al cliente.
            logger.exception(
                "Falló el publicador post-commit para el evento %s.", event.nombre
            )
