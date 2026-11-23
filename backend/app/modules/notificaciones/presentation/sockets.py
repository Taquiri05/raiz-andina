"""Presentación Socket.IO: sesión, parsing y unión a salas autorizadas."""
from flask import session
from flask_socketio import join_room, leave_room

from app.modules.notificaciones.application.service import ServicioNotificaciones
from app.modules.notificaciones.domain.salas import (
    ContextoRealtime,
    sala_admin_sede,
    sala_kds,
    sala_lista_espera,
    sala_mozo,
    sala_pedido,
    sala_reserva,
    sala_usuario,
)


def _guardar_contexto(contexto: ContextoRealtime) -> None:
    session["socket_auth"] = {
        "tipo": contexto.tipo,
        "usuario_id": contexto.usuario_id,
        "rol": contexto.rol,
        "sede_id": contexto.sede_id,
        "pedido_id": contexto.pedido_id,
        "reserva_id": contexto.reserva_id,
        "lista_espera_id": contexto.lista_espera_id,
    }


def _contexto_sesion() -> ContextoRealtime | None:
    datos = session.get("socket_auth")
    if not isinstance(datos, dict) or datos.get("tipo") not in {"usuario", "invitado", "invitado_reserva", "invitado_lista_espera"}:
        return None
    return ContextoRealtime(
        tipo=datos["tipo"],
        usuario_id=datos.get("usuario_id"),
        rol=datos.get("rol"),
        sede_id=datos.get("sede_id"),
        pedido_id=datos.get("pedido_id"),
        reserva_id=datos.get("reserva_id"),
        lista_espera_id=datos.get("lista_espera_id"),
    )


def _entero(datos, campo: str) -> int | None:
    if not isinstance(datos, dict):
        return None
    try:
        return int(datos.get(campo))
    except (TypeError, ValueError):
        return None


def registrar_handlers(socketio_instance, servicio: ServicioNotificaciones) -> None:
    """Registra handlers contra la instancia Socket.IO actual de Flask."""

    def conectar(auth=None):
        contexto = servicio.autenticar_handshake(auth)
        if contexto is None:
            return False
        _guardar_contexto(contexto)
        return True

    def seguir_pedido(datos):
        pedido_id = _entero(datos, "pedido_id")
        pedido = (
            servicio.pedido_autorizado(_contexto_sesion(), pedido_id)
            if pedido_id is not None
            else None
        )
        if pedido is None:
            return {"ok": False}
        join_room(sala_pedido(pedido.id))
        return {"ok": True}

    def dejar_pedido(datos):
        pedido_id = _entero(datos, "pedido_id")
        pedido = (
            servicio.pedido_autorizado(_contexto_sesion(), pedido_id)
            if pedido_id is not None
            else None
        )
        if pedido is None:
            return {"ok": False}
        leave_room(sala_pedido(pedido.id))
        return {"ok": True}

    def unirse_kds(datos):
        sede_id = _entero(datos, "sede_id")
        if sede_id is None or not servicio.kds_autorizado(_contexto_sesion(), sede_id):
            return {"ok": False}
        join_room(sala_kds(sede_id))
        return {"ok": True}

    def dejar_kds(datos):
        sede_id = _entero(datos, "sede_id")
        if sede_id is None or not servicio.kds_autorizado(_contexto_sesion(), sede_id):
            return {"ok": False}
        leave_room(sala_kds(sede_id))
        return {"ok": True}

    def unirse_salon(datos):
        sede_id = _entero(datos, "sede_id")
        if sede_id is None or not servicio.salon_autorizado(_contexto_sesion(), sede_id):
            return {"ok": False}
        join_room(sala_mozo(sede_id))
        return {"ok": True}

    def seguir_reserva(datos):
        reserva_id = _entero(datos, "reserva_id")
        if reserva_id is None or not servicio.reserva_autorizada(_contexto_sesion(), reserva_id):
            return {"ok": False}
        join_room(sala_reserva(reserva_id))
        return {"ok": True}

    def seguir_lista_espera(datos):
        entrada_id = _entero(datos, "lista_espera_id")
        entrada = (
            servicio.lista_espera_autorizada(_contexto_sesion(), entrada_id)
            if entrada_id is not None
            else None
        )
        if entrada is None:
            return {"ok": False}
        join_room(sala_lista_espera(entrada.id))
        return {"ok": True}

    def unirse_mi_cuenta(_datos=None):
        contexto = _contexto_sesion()
        if not servicio.cuenta_propia_autorizada(contexto):
            return {"ok": False}
        join_room(sala_usuario(contexto.usuario_id))
        return {"ok": True}

    def unirse_reportes_personales(_datos=None):
        contexto = _contexto_sesion()
        if not servicio.reportes_personales_autorizados(contexto):
            return {"ok": False}
        join_room(sala_usuario(contexto.usuario_id))
        return {"ok": True}

    def unirse_alertas_inventario(datos):
        sede_id = _entero(datos, "sede_id")
        if (
            sede_id is None
            or not servicio.alertas_inventario_autorizadas(_contexto_sesion(), sede_id)
        ):
            return {"ok": False}
        join_room(sala_admin_sede(sede_id))
        return {"ok": True}

    socketio_instance.on_event("connect", conectar)
    socketio_instance.on_event("seguir_pedido", seguir_pedido)
    socketio_instance.on_event("dejar_pedido", dejar_pedido)
    socketio_instance.on_event("unirse_kds", unirse_kds)
    socketio_instance.on_event("unirse_alertas_inventario", unirse_alertas_inventario)
    # Nombre genérico: la sala del administrador recibe todas las alertas operativas.
    socketio_instance.on_event("unirse_alertas_operativas", unirse_alertas_inventario)
    socketio_instance.on_event("dejar_kds", dejar_kds)
    socketio_instance.on_event("unirse_salon", unirse_salon)
    socketio_instance.on_event("unirse_mi_cuenta", unirse_mi_cuenta)
    socketio_instance.on_event("unirse_reportes_personales", unirse_reportes_personales)
    socketio_instance.on_event("seguir_reserva", seguir_reserva)
    socketio_instance.on_event("seguir_lista_espera", seguir_lista_espera)
