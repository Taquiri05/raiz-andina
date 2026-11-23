"""Fachada compatible del módulo Sedes."""
from app.modules.sedes.bootstrap import crear_servicio_sedes
from app.modules.sedes.domain.configuracion import ErrorReglaSedes
from app.utils.exceptions import ServiceError


def _delegar(funcion, *args, **kwargs):
    try:
        return funcion(*args, **kwargs)
    except ErrorReglaSedes as error:
        raise ServiceError(error.mensaje, error.status_code, campo=error.campo) from error


def listar_sedes_activas() -> list[dict]:
    return _delegar(crear_servicio_sedes().listar_sedes_activas)


def listar_sedes_admin() -> list[dict]:
    return _delegar(crear_servicio_sedes().listar_sedes_admin)


def crear_sede(datos: dict, actor_id=None) -> dict:
    return _delegar(crear_servicio_sedes().crear_sede, datos, actor_id=actor_id)


def actualizar_sede(sede_id: int, datos: dict, actor_id=None) -> dict:
    return _delegar(crear_servicio_sedes().actualizar_sede, sede_id, datos, actor_id=actor_id)


def cambiar_estado_sede(sede_id: int, activa: bool, actor_id=None) -> dict:
    return _delegar(crear_servicio_sedes().cambiar_estado_sede, sede_id, activa, actor_id=actor_id)


def obtener_configuracion(sede_id: int | None = None) -> dict:
    """Fachada compatible para configuración global o por sede."""
    return _delegar(crear_servicio_sedes().obtener_configuracion, sede_id=sede_id)


def actualizar_configuracion(datos, sede_id: int | None = None) -> None:
    """Fachada compatible para parámetros de configuración."""
    return _delegar(crear_servicio_sedes().actualizar_configuracion, datos, sede_id=sede_id)


def listar_parametros() -> list[dict]:
    """Fachada compatible para el listado administrativo de parámetros."""
    return _delegar(crear_servicio_sedes().listar_parametros)


def actualizar_parametro(parametro_id: int, valor, actor_id=None) -> dict:
    """Fachada compatible para editar un parámetro individual."""
    return _delegar(
        crear_servicio_sedes().actualizar_parametro,
        parametro_id,
        valor,
        actor_id=actor_id,
    )
