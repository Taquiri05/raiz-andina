"""Conceptos de negocio puros del módulo Pagos.

Este módulo no conoce Flask, SQLAlchemy ni el proveedor de cobros. Las
entidades ORM heredadas se adaptarán desde infraestructura durante la
migración, pero los casos de uso ya pueden expresar sus invariantes usando
estos valores.
"""
from enum import StrEnum
from typing import Any

from app.core.domain import DomainEvent, InvariantViolation


class EstadoPago(StrEnum):
    """Estados persistidos y permitidos para un intento de pago."""

    PENDIENTE = "PENDIENTE"
    CONFIRMADO = "CONFIRMADO"
    FALLIDO = "FALLIDO"
    REEMBOLSADO = "REEMBOLSADO"


def evento_pago_confirmado(
    *,
    pago_id: int,
    pedido_id: int,
    codigo: str,
    sede_id: int,
    estado: str,
    estado_pago: str,
) -> DomainEvent:
    """Construye el hecho publicado tras confirmar un pago.

    La compatibilidad con el bus existente se conserva porque el payload
    mantiene exactamente las claves que consumen Cocina y Socket.IO.
    """
    if estado_pago != EstadoPago.CONFIRMADO:
        raise InvariantViolation(
            "Un evento pago_confirmado requiere estado_pago CONFIRMADO."
        )
    datos: dict[str, Any] = {
        "pago_id": pago_id,
        "pedido_id": pedido_id,
        "codigo": codigo,
        "sede_id": sede_id,
        "estado": estado,
        "estado_pago": estado_pago,
    }
    return DomainEvent("pago_confirmado", datos)
