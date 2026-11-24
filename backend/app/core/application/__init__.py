"""Contratos de la capa de aplicación compartidos entre módulos.

Los casos de uso dependen de estas abstracciones, no de Flask, SQLAlchemy ni
adaptadores concretos. Las implementaciones se encuentran en
``app.core.infrastructure`` y se conectan desde el composition root.
"""

from .clock import Clock
from .events import AfterCommitEvents
from .ports import EventPublisher
from .uow import UnitOfWork

__all__ = ("AfterCommitEvents", "Clock", "EventPublisher", "UnitOfWork")
