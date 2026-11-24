"""Paginación pura de listados administrativos (`page`, `page_size`)."""
from dataclasses import dataclass
from typing import Any

PAGE_SIZE_DEFECTO = 20
PAGE_SIZE_MAXIMO = 100


@dataclass(frozen=True, slots=True)
class Paginacion:
    page: int
    page_size: int

    @property
    def desplazamiento(self) -> int:
        return (self.page - 1) * self.page_size


def paginacion_solicitada(page: int | None, page_size: int | None) -> Paginacion | None:
    """None si el cliente no pidió paginar (contrato histórico sin paginación).

    Valores fuera de rango se acotan: página mínima 1 y tamaño entre 1 y 100.
    """
    if page is None and page_size is None:
        return None
    tamano = PAGE_SIZE_DEFECTO if page_size is None else min(max(page_size, 1), PAGE_SIZE_MAXIMO)
    return Paginacion(page=max(page or 1, 1), page_size=tamano)


def pagina_de(items: list[Any], total: int, paginacion: Paginacion) -> dict[str, Any]:
    return {
        "items": items,
        "total": total,
        "page": paginacion.page,
        "page_size": paginacion.page_size,
        "pages": max((total + paginacion.page_size - 1) // paginacion.page_size, 1),
    }
