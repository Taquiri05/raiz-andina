"""Acumulación de eventos para publicar solo después de un commit exitoso."""
from collections.abc import Iterable

from app.core.domain import DomainEvent


class AfterCommitEvents:
    """Buffer de eventos asociado a una unidad de trabajo.

    Los casos de uso registran hechos de dominio durante una transacción. La
    infraestructura drena el buffer únicamente después de que el commit se
    haya completado; un rollback lo descarta por completo.
    """

    def __init__(self) -> None:
        self._events: list[DomainEvent] = []

    def add(self, event: DomainEvent) -> None:
        self._events.append(event)

    def extend(self, events: Iterable[DomainEvent]) -> None:
        self._events.extend(events)

    def drain(self) -> tuple[DomainEvent, ...]:
        events = tuple(self._events)
        self._events.clear()
        return events

    def discard(self) -> None:
        self._events.clear()
