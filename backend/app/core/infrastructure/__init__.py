"""Implementaciones técnicas de los contratos transversales.

Esta capa puede depender de librerías y de los puertos de aplicación, pero
nunca es importada por el dominio.
"""

from .clock import SystemClock
from .events import InProcessEventPublisher

__all__ = ("InProcessEventPublisher", "SystemClock")
