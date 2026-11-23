"""Fachada compatible del job de conciliación de Pagos."""
from app.modules.pagos.presentation.jobs import ejecutar_conciliacion_pagos

__all__ = ("ejecutar_conciliacion_pagos",)
