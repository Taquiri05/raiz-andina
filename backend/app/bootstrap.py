"""Composition root de dependencias Clean Architecture.

La factory actual sigue usando las extensiones heredadas. Los módulos nuevos
pedirán estas dependencias explícitamente y se conectarán aquí de manera
gradual, sin convertir ``current_app`` en un service locator de dominio.
"""
from dataclasses import dataclass
from typing import Any

from app.core.application import Clock, EventPublisher
from app.core.infrastructure import InProcessEventPublisher, SystemClock
from app.core.infrastructure.sqlalchemy import SqlAlchemyUnitOfWork


@dataclass(frozen=True, slots=True)
class CoreDependencies:
    """Dependencias transversales disponibles para los módulos migrados."""

    clock: Clock
    event_publisher: EventPublisher

    def new_unit_of_work(self, session: Any) -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(session, self.event_publisher)


def build_core_dependencies() -> CoreDependencies:
    """Construye las implementaciones de producción sin tocar la app heredada."""
    return CoreDependencies(
        clock=SystemClock(),
        event_publisher=InProcessEventPublisher(),
    )
