"""Consulta de solo lectura del catálogo vigente para otros módulos (p. ej. repetir un pedido)."""
from dataclasses import dataclass
from typing import Any

from .ports import LecturaProductos


@dataclass(slots=True)
class ConsultarProductosVigentes:
    """Devuelve los datos vigentes de varios productos con una sola lectura."""

    lectura: LecturaProductos

    def ejecutar(self, ids: list[int]) -> dict[int, dict[str, Any]]:
        unicos = list(dict.fromkeys(ids))
        return self.lectura.leer_productos(unicos) if unicos else {}
