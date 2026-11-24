"""Primitivas puras compartidas por los dominios del monolito modular.

Este paquete es deliberadamente pequeño: no conoce Flask, SQLAlchemy ni
ningún adaptador. Los módulos de negocio pueden importar estas primitivas sin
invertir la regla de dependencias de Clean Architecture.
"""

from .errors import DomainError, InvariantViolation
from .events import DomainEvent

__all__ = ("DomainError", "InvariantViolation", "DomainEvent")
