"""Fachada compatible de los esquemas de Reservas."""
from app.modules.reservas.presentation.schemas import (
    ReservaCancelarSchema,
    ReservaCreateSchema,
    ReservaDisponibilidadSchema,
    ReservaEstadoSchema,
)

__all__ = (
    "ReservaCancelarSchema",
    "ReservaCreateSchema",
    "ReservaDisponibilidadSchema",
    "ReservaEstadoSchema",
)
