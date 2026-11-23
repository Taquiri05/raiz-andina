"""Invariantes de stock sin dependencias de infraestructura."""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, Mapping


UNIDADES_INSUMO = ("KG", "G", "L", "ML", "UNIDAD")
TIPOS_MOVIMIENTO = ("ENTRADA", "SALIDA_VENTA", "AJUSTE", "REVERSION")


@dataclass(frozen=True, slots=True)
class InsumoInsuficiente(Exception):
    """Señala el insumo que no permite completar una venta."""

    insumo_id: int
    requerido: Decimal
    disponible: Decimal


def calcular_consumo_por_insumo(
    lineas_pedido: Iterable[tuple[int, int]],
    recetas_por_producto: Mapping[int, Iterable[tuple[int, Decimal]]],
) -> dict[int, Decimal]:
    """Agrupa las cantidades requeridas por todas las líneas de un pedido.

    Cada línea es ``(producto_id, cantidad)`` y una receta contiene pares
    ``(insumo_id, cantidad_por_unidad)``. Los productos sin receta no
    consumen stock, una decisión explícita que permite administrar la carta
    mientras se completa el inventario de cada sede.
    """
    consumo: defaultdict[int, Decimal] = defaultdict(lambda: Decimal("0"))
    for producto_id, cantidad in lineas_pedido:
        for insumo_id, cantidad_por_unidad in recetas_por_producto.get(producto_id, ()):
            consumo[insumo_id] += Decimal(str(cantidad)) * Decimal(str(cantidad_por_unidad))
    return dict(consumo)


def productos_sin_stock(
    recetas_por_producto: Mapping[int, Iterable[tuple[int, Decimal]]],
    stock_por_insumo: Mapping[int, Decimal],
) -> set[int]:
    """Devuelve productos cuya receta ya no alcanza para una unidad."""
    agotados: set[int] = set()
    for producto_id, ingredientes in recetas_por_producto.items():
        for insumo_id, cantidad in ingredientes:
            if Decimal(str(stock_por_insumo.get(insumo_id, 0))) < Decimal(str(cantidad)):
                agotados.add(producto_id)
                break
    return agotados
