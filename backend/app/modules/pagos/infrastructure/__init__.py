"""Adaptadores técnicos del módulo Pagos."""

from .uow import SqlAlchemyPagosUnitOfWork

__all__ = ("SqlAlchemyPagosUnitOfWork",)
