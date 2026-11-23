"""Distintivo virtual «Más vendido», calculado desde la fuente D1."""
from dataclasses import dataclass
from typing import Any

from app.core.application import Clock
from app.core.domain.tiempo import a_columna

from .ports import CacheMasVendidos, ConsultaMasVendidos

ETIQUETA_MAS_VENDIDO = "MAS_VENDIDO"


def sin_mas_vendido_manual(etiquetas: list[str] | tuple[str, ...] | None) -> list[str]:
    """Las filas históricas manuales se conservan, pero no se exponen."""
    return [etiqueta for etiqueta in (etiquetas or []) if etiqueta != ETIQUETA_MAS_VENDIDO]


@dataclass(slots=True)
class DestacadosMasVendidos:
    consulta: ConsultaMasVendidos
    cache: CacheMasVendidos
    clock: Clock

    def aplicar(self, sede_id: int, productos: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Añade un único distintivo virtual al primer producto activo del ranking."""
        fecha_corte = a_columna(self.clock.now()).date()
        ranking = self.cache.obtener_mas_vendidos(
            sede_id,
            fecha_corte,
            lambda sede: self.consulta.productos_mas_vendidos(sede, fecha_corte),
        )
        activos = {producto["id"] for producto in productos if producto.get("activo", True)}
        ganador = next((producto_id for producto_id in ranking if producto_id in activos), None)
        for producto in productos:
            etiquetas = sin_mas_vendido_manual(producto.get("etiquetas"))
            if producto["id"] == ganador:
                etiquetas.insert(0, ETIQUETA_MAS_VENDIDO)
            producto["etiquetas"] = etiquetas
        return productos
