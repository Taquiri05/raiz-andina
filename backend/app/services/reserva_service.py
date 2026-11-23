"""Fachada compatible del módulo Reservas."""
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


def validar_disponibilidad_mesa(mesa_id, sede_id, fecha, hora) -> bool:
    return _delegar(
        crear_servicio_reservas().validar_disponibilidad_mesa,
        mesa_id,
        sede_id,
        fecha,
        hora,
    )


def asignar_mesa_automatica(sede_id, fecha, hora, num_personas, tipo_ocasion):
    mesa = _delegar(
        crear_servicio_reservas().asignar_mesa_automatica,
        sede_id,
        fecha,
        hora,
        num_personas,
        tipo_ocasion,
    )
    return SimpleNamespace(**mesa) if mesa else None


def consultar_disponibilidad(sede_id, fecha, tipo_ocasion, num_personas, hora=None) -> dict:
    return _delegar(
        crear_servicio_reservas().consultar_disponibilidad,
        sede_id,
        fecha,
        tipo_ocasion,
        num_personas,
        hora,
    )


def crear_reserva(datos: dict) -> dict:
    return _delegar(crear_servicio_reservas().crear_reserva, datos)


def listar_reservas(fecha=None, estado=None, sede_id=None) -> list[dict]:
    return _delegar(crear_servicio_reservas().listar_reservas, fecha, estado, sede_id)


def obtener_reserva(reserva_id: int, sede_id: int | None = None) -> dict:
    return _delegar(crear_servicio_reservas().obtener_reserva, reserva_id, sede_id)


def actualizar_estado_reserva(
    reserva_id: int, nuevo_estado: str, sede_id: int | None = None
) -> dict:
    return _delegar(
        crear_servicio_reservas().actualizar_estado_reserva,
        reserva_id,
        nuevo_estado,
        sede_id,
    )


def cancelar_reserva_por_codigo(codigo_confirmacion: str) -> None:
    return _delegar(
        crear_servicio_reservas().cancelar_reserva_por_codigo, codigo_confirmacion
    )
