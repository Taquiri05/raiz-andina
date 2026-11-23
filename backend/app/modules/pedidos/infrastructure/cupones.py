"""Adaptador del puerto de cupones: traduce Fidelización al contrato de errores de Pedidos."""
from decimal import Decimal
from typing import Any

from app.modules.fidelizacion.bootstrap import crear_reservador_cupones
from app.modules.fidelizacion.domain.reglas import ErrorFidelizacion
from app.utils.exceptions import ServiceError


class CuponesDeFidelizacion:
    """Implementa `PuertoCupones` sin que Pedidos conozca modelos ni reglas del programa."""

    def reservar(self, usuario_id: int, codigo: str, subtotal: Any) -> dict[str, Any]:
        try:
            return crear_reservador_cupones().reservar(usuario_id, codigo, Decimal(str(subtotal)))
        except ErrorFidelizacion as error:
            raise ServiceError(error.mensaje, error.status_code, campo=error.campo) from error


def crear_puerto_cupones() -> CuponesDeFidelizacion:
    return CuponesDeFidelizacion()
