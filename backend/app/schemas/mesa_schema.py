"""Fachada compatible de los esquemas de Mesas."""
from app.modules.reservas.presentation.schemas import (
    MesaCreateSchema,
    MesaEstadoSchema,
    MesaUpdateSchema,
)

__all__ = ("MesaCreateSchema", "MesaEstadoSchema", "MesaUpdateSchema")
