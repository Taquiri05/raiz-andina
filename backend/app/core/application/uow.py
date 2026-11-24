"""Contrato de unidad de trabajo de aplicación."""
from typing import Protocol, Self

from .events import AfterCommitEvents


class UnitOfWork(Protocol):
    """Agrupa repositorios y una única transacción por caso de uso.

    Los repositorios concretos pertenecen a cada módulo. Este contrato común
    solo fija el ciclo transaccional y el buffer de eventos posterior al
    commit, para que ningún repositorio haga commit por su cuenta.
    """

    events: AfterCommitEvents

    def __enter__(self) -> Self:
        """Abre el ámbito de trabajo."""

    def __exit__(self, exc_type, exc_value, traceback) -> bool | None:
        """Revierte el ámbito si sale con error y nunca silencia excepciones."""

    def commit(self) -> None:
        """Confirma todos los cambios persistentes una sola vez."""

    def rollback(self) -> None:
        """Revierte todos los cambios persistentes y descarta eventos."""
