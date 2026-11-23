"""Fachada compatible del servicio transversal de auditoría."""
from app.core.application.auditoria import logger
from app.core.auditoria import crear_servicio_auditoria
from app.core.domain.auditoria import CAMPOS
from app.core.domain.auditoria import ErrorConsultaAuditoria
from app.utils.exceptions import ServiceError


def registrar_auditoria(usuario_id, sede_id, accion, entidad, entidad_id=None,
                        datos_antes=None, datos_despues=None):
    """Registra después del commit y nunca propaga fallos al negocio."""
    return crear_servicio_auditoria().registrar(
        usuario_id, sede_id, accion, entidad, entidad_id, datos_antes, datos_despues
    )


def listar_auditoria(filtros):
    """Consulta inmutable compatible con el contrato administrativo."""
    try:
        return crear_servicio_auditoria().listar(filtros)
    except ErrorConsultaAuditoria as error:
        raise ServiceError(error.mensaje, error.status_code) from error
