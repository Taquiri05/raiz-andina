"""Fachada compatible del módulo Reservas para las operaciones de mesas."""
from types import SimpleNamespace

from app.modules.reservas.bootstrap import crear_servicio_reservas
from app.modules.reservas.domain.reglas import ErrorReglaReserva
from app.utils.exceptions import ServiceError


def _delegar(funcion, *args, **kwargs):
    try:
        return funcion(*args, **kwargs)
    except ErrorReglaReserva as error:
        raise ServiceError(
            error.mensaje,
            error.status_code,
            campo=error.campo,
            detalles=error.detalles,
        ) from error


def listar_mesas(solo_activas: bool = True, sede_id: int | None = None) -> list[dict]:
    return _delegar(crear_servicio_reservas().listar_mesas, solo_activas, sede_id)


def obtener_mesa(mesa_id: int, sede_id: int | None = None):
    """Conserva el acceso por atributos que usaba el contrato heredado."""
    return SimpleNamespace(
        **_delegar(crear_servicio_reservas().obtener_mesa, mesa_id, sede_id)
    )


def crear_mesa(datos: dict, sede_id: int) -> dict:
    return _delegar(crear_servicio_reservas().crear_mesa, datos, sede_id)


def actualizar_mesa(mesa_id: int, datos: dict, sede_id: int | None = None) -> dict:
    return _delegar(crear_servicio_reservas().actualizar_mesa, mesa_id, datos, sede_id)


def cambiar_estado_mesa(mesa_id: int, activo: bool, sede_id: int | None = None) -> None:
    return _delegar(
        crear_servicio_reservas().cambiar_estado_mesa, mesa_id, activo, sede_id
    )
