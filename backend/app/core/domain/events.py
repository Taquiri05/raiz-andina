"""Representación inmutable de eventos de dominio.

El despacho sigue ocurriendo fuera de este paquete. Un caso de uso recolecta
estos eventos y los entrega al publicador solo después de confirmar su unidad
de trabajo.
"""
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any, Mapping

from .errors import InvariantViolation
from .tiempo import ahora_lima


def _ahora_utc() -> datetime:
    return ahora_lima()


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """Hecho de negocio serializable y no modificable tras su creación."""

    nombre: str
    datos: Mapping[str, Any] = field(default_factory=dict)
    ocurrido_en: datetime = field(default_factory=_ahora_utc)

    def __post_init__(self) -> None:
        if not self.nombre or not self.nombre.strip():
            raise InvariantViolation("Un evento de dominio requiere un nombre.")
        object.__setattr__(self, "datos", MappingProxyType(dict(self.datos)))
