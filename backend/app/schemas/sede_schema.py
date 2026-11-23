"""Fachada compatible de esquemas HTTP de Sedes."""
from app.modules.sedes.presentation.schemas import (
    SedeCreateSchema,
    SedeEstadoSchema,
    SedeUpdateSchema,
)

__all__ = ("SedeCreateSchema", "SedeEstadoSchema", "SedeUpdateSchema")
