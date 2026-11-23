"""Reglas para repetir un pedido anterior (HU-23, RF-PED-09).

Dominio puro: decide qué líneas del pedido original se pueden volver a poner en
el carrito y, si no, por qué. Nunca modifica cantidades ni notas.
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping, Sequence

from .errores import ErrorPedidos

NO_EXISTE = "NO_EXISTE"
OTRA_SEDE = "OTRA_SEDE"
DESACTIVADO = "DESACTIVADO"
AGOTADO = "AGOTADO"

# Orden de precedencia cuando se cumplen varios motivos a la vez.
MOTIVOS_EN_ORDEN = (NO_EXISTE, OTRA_SEDE, DESACTIVADO, AGOTADO)

MENSAJE_PEDIDO_NO_ENCONTRADO = "Pedido no encontrado."


def pedido_no_encontrado() -> ErrorPedidos:
    """404 único: inexistente, ajeno o EN_MESA no se distinguen."""
    return ErrorPedidos(MENSAJE_PEDIDO_NO_ENCONTRADO, 404)


@dataclass(frozen=True, slots=True)
class LineaAgregable:
    producto_id: int
    nombre: str
    cantidad: int
    nota: str | None
    precio_original: Decimal
    precio_actual: Decimal
    imagen_url: str | None = None


@dataclass(frozen=True, slots=True)
class LineaNoDisponible:
    producto_id: int
    nombre: str
    motivo: str


def clasificar_motivo(producto: Mapping[str, Any] | None, sede_id: int) -> str | None:
    """Devuelve el motivo por el que no se puede repetir, o None si se puede.

    Solo mira las banderas de RN-07 (activo, agotado_manual, agotado_auto): la
    cantidad nunca se compara con inventario, eso lo decide el checkout.
    """
    if producto is None:
        return NO_EXISTE
    if producto["sede_id"] != sede_id:
        return OTRA_SEDE
    if not producto["activo"]:
        return DESACTIVADO
    if producto["agotado_manual"] or producto["agotado_auto"]:
        return AGOTADO
    return None


def armar_lineas(
    detalles: Sequence[Mapping[str, Any]],
    productos: Mapping[int, Mapping[str, Any]],
    sede_id: int,
) -> tuple[list[LineaAgregable], list[LineaNoDisponible]]:
    """Separa las líneas del pedido original en agregables y no disponibles."""
    agregables: list[LineaAgregable] = []
    no_disponibles: list[LineaNoDisponible] = []
    for detalle in detalles:
        producto = productos.get(detalle["producto_id"])
        motivo = clasificar_motivo(producto, sede_id)
        if motivo:
            no_disponibles.append(
                LineaNoDisponible(detalle["producto_id"], detalle["nombre_producto"], motivo)
            )
            continue
        agregables.append(
            LineaAgregable(
                producto_id=detalle["producto_id"],
                nombre=producto["nombre"],
                cantidad=detalle["cantidad"],
                nota=detalle.get("nota"),
                precio_original=Decimal(str(detalle["precio_unitario"])),
                precio_actual=Decimal(str(producto["precio"])),
                imagen_url=producto.get("imagen_url"),
            )
        )
    return agregables, no_disponibles
