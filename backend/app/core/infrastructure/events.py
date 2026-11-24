"""Adaptador del bus síncrono existente al puerto de aplicación."""
import logging

from app.core.application import EventPublisher
from app.core.domain import DomainEvent
from app.core.events import publish as legacy_publish

logger = logging.getLogger(__name__)


class InProcessEventPublisher(EventPublisher):
    """Publica eventos nuevos mediante el bus actual durante la transición.

    ``core.events`` ya aísla fallos de suscriptores. Este segundo aislamiento
    protege la operación ya confirmada incluso si en el futuro se reemplaza
    ese bus por otro adaptador defectuoso.
    """

    def publish(self, event: DomainEvent) -> None:
        try:
            legacy_publish(event.nombre, dict(event.datos))
        except Exception:
            logger.exception(
                "Falló el publicador posterior al commit para el evento %s.",
                event.nombre,
            )
