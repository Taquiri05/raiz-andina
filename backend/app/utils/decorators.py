"""Fachada de autorización compatible con el módulo Autenticación."""
from app.modules.autenticacion.domain.reglas import ErrorAutenticacion, verificar_alcance_sede
from app.modules.autenticacion.presentation.security import (
    alcance_sede_actual,
    rol_requerido,
    staff_requerido,
)
from app.utils.exceptions import ServiceError


def verificar_sede(alcance_sede, sede_id_recurso):
    """Conserva el error de servicio histórico para módulos aún no migrados."""
    try:
        verificar_alcance_sede(alcance_sede, sede_id_recurso)
    except ErrorAutenticacion as error:
        raise ServiceError(error.mensaje, error.status_code, campo=error.campo) from error


__all__ = ("alcance_sede_actual", "rol_requerido", "staff_requerido", "verificar_sede")
