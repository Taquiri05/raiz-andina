"""Composition root del módulo Notificaciones."""
from app.core.events import subscribe

from .application.service import ServicioNotificaciones
from .infrastructure.acceso import (
    AutenticadorRealtimeSqlAlchemy,
    RepositorioListaEsperaRealtimeSqlAlchemy,
    RepositorioPedidosRealtimeSqlAlchemy,
)
from .infrastructure.realtime_socketio import SocketIORealtimePublisher
from .presentation.sockets import registrar_handlers

_servicio: ServicioNotificaciones | None = None


def crear_servicio_notificaciones(socketio_instance) -> ServicioNotificaciones:
    return ServicioNotificaciones(
        AutenticadorRealtimeSqlAlchemy(),
        RepositorioPedidosRealtimeSqlAlchemy(),
        SocketIORealtimePublisher(socketio_instance),
        RepositorioListaEsperaRealtimeSqlAlchemy(),
    )


def _servicio_actual() -> ServicioNotificaciones:
    if _servicio is None:
        raise RuntimeError("Notificaciones no fue configurado.")
    return _servicio


def _pedido_actualizado(datos: dict) -> None:
    _servicio_actual().notificar_pedido_actualizado(datos)


def _pago_confirmado(datos: dict) -> None:
    _servicio_actual().notificar_pago_confirmado(datos)


def _alerta_inventario(datos: dict) -> None:
    _servicio_actual().notificar_alerta_inventario(datos)


def _nivel_cambiado(datos: dict) -> None:
    _servicio_actual().notificar_nivel_cambiado(datos)


def _puntos_acreditados(datos: dict) -> None:
    _servicio_actual().notificar_puntos_acreditados(datos)


def _mesa_estado(datos: dict) -> None:
    _servicio_actual().notificar_mesa_estado(datos)


def _cuenta_actualizada(datos: dict) -> None:
    _servicio_actual().notificar_cuenta_actualizada(datos)


def _pedido_de_mesa(datos: dict) -> None:
    _servicio_actual().notificar_pedido_de_mesa(datos)


def _pedido_demorado(datos: dict) -> None:
    _servicio_actual().notificar_pedido_demorado(datos)


def _pedido_vencido(datos: dict) -> None:
    _servicio_actual().notificar_pedido_vencido(datos)


def _pago_por_devolver(datos: dict) -> None:
    _servicio_actual().notificar_pago_por_devolver(datos)


def _lista_espera_actualizada(datos: dict) -> None:
    _servicio_actual().notificar_lista_espera(datos)


def _reserva_creada(datos: dict) -> None:
    _servicio_actual().notificar_reserva("creada", datos)


def _reserva_cancelada(datos: dict) -> None:
    _servicio_actual().notificar_reserva("cancelada", datos)


def _reserva_asistio(datos: dict) -> None:
    _servicio_actual().notificar_reserva("asistio", datos)


def registrar_eventos(socketio_instance) -> None:
    """Conecta handlers Socket.IO y suscriptores post-commit del dominio."""
    global _servicio
    _servicio = crear_servicio_notificaciones(socketio_instance)
    registrar_handlers(socketio_instance, _servicio)
    # Estas funciones de módulo son estables: el bus evita duplicarlas cuando
    # la factoría crea varias aplicaciones dentro de la misma suite.
    subscribe("pedido_estado_cambiado", _pedido_actualizado)
    subscribe("pago_confirmado", _pago_confirmado)
    subscribe("inventario_stock_bajo", _alerta_inventario)
    subscribe("inventario_incidente_stock", _alerta_inventario)
    subscribe("pedido_vencido_cancelado", _pedido_vencido)
    subscribe("pedido_demorado", _pedido_demorado)
    subscribe("pago_por_devolver", _pago_por_devolver)
    # Un pedido en mesa entra al KDS al enviarse: mismo aviso que un pago confirmado.
    subscribe("pedido_enviado_cocina", _pago_confirmado)
    subscribe("nivel_cambiado", _nivel_cambiado)
    subscribe("puntos_acreditados", _puntos_acreditados)
    subscribe("mesa_estado_cambiado", _mesa_estado)
    subscribe("cuenta_actualizada", _cuenta_actualizada)
    subscribe("pedido_estado_cambiado", _pedido_de_mesa)
    subscribe("reserva_creada", _reserva_creada)
    subscribe("reserva_cancelada", _reserva_cancelada)
    subscribe("reserva_asistio", _reserva_asistio)
    subscribe("lista_espera_actualizada", _lista_espera_actualizada)
