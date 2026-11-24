"""Puertos de salida transversales de los casos de uso."""
from typing import Protocol

from app.core.domain import DomainEvent


class EventPublisher(Protocol):
    """Publica un evento únicamente cuando la UoW ya confirmó sus cambios."""

    def publish(self, event: DomainEvent) -> None:
        """Entrega el evento a sus suscriptores secundarios."""
