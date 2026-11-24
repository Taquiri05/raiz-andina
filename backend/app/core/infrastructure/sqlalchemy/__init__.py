"""Adaptadores SQLAlchemy compartidos entre módulos."""

from .uow import SqlAlchemyUnitOfWork

__all__ = ("SqlAlchemyUnitOfWork",)
