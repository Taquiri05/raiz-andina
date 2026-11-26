"""Rutas HTTP preservando los contratos de Mesas y Reservas."""
from datetime import date

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required
from marshmallow import ValidationError

from app.core.domain.paginacion import paginacion_solicitada
from app.modules.reservas.bootstrap import crear_servicio_reservas, obtener_limiter
from app.modules.reservas.domain.acceso import CredencialReserva
from app.modules.reservas.domain.reglas import ErrorReglaReserva
from app.utils.decorators import alcance_sede_actual, rol_requerido, staff_requerido
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

from .schemas import (
    MesaCreateSchema,
    MesaEstadoSchema,
    MesaUpdateSchema,
    ReservaCancelarSchema,
    ReservaCreateRegistradoSchema,
    ReservaCreateSchema,
    ReservaDisponibilidadSchema,
    ReservaEstadoSchema,
)

limiter = obtener_limiter()
mesas_bp = Blueprint("mesas", __name__, url_prefix="/api/mesas")
reservas_bp = Blueprint("reservas", __name__, url_prefix="/api/reservas")


def _manejar_error(error: ErrorReglaReserva):
    respuesta = {"error": error.mensaje}
    if error.codigo:
        respuesta["codigo"] = error.codigo
    if error.campo:
        respuesta["campo"] = error.campo
    if error.detalles:
        respuesta["detalles"] = error.detalles
    return jsonify(respuesta), error.status_code


def _validar(schema, datos):
    try:
        return schema.load(datos), None
    except ValidationError as error:
        return None, (jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400)


def _usuario_cliente_id() -> int | None:
    """Id del cliente registrado según el JWT (nunca del cuerpo); el personal no es dueño de reservas."""
    identidad = get_jwt_identity()
    if identidad and get_jwt().get("rol") == "CLIENTE":
        return int(identidad)
    return None


def _credencial() -> CredencialReserva:
    return CredencialReserva(
        usuario_id=_usuario_cliente_id(), token=request.headers.get("X-Reserva-Token")
    )


def _limite_acceso():
    return current_app.config["RATELIMIT_RESERVA_ACCESO"]


def _actor_id() -> int | None:
    identidad = get_jwt_identity()
    return int(identidad) if identidad else None


def _sede_administrativa(datos: dict | None = None) -> int:
    sede_id = alcance_sede_actual()
    if sede_id is not None:
        return sede_id
    if datos and datos.get("sede_id"):
        return datos["sede_id"]
    raise ErrorReglaReserva("Debe indicar la sede.", 400, campo="sede_id")


@mesas_bp.route("", methods=["GET"])
@staff_requerido
@swag_from(ruta_openapi("mesas/listar.yml"))
def listar_mesas():
    # `todas=1`: el panel de administración también necesita ver las mesas desactivadas para reactivarlas.
    incluir_inactivas = request.args.get("todas", "").lower() in ("1", "true")
    return jsonify(
        crear_servicio_reservas().listar_mesas(
            solo_activas=not incluir_inactivas, sede_id=alcance_sede_actual()
        )
    ), 200


@mesas_bp.route("", methods=["POST"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("mesas/crear.yml"))
def crear_mesa():
    datos, error = _validar(MesaCreateSchema(), request.get_json() or {})
    if error:
        return error
    try:
        return jsonify(
            crear_servicio_reservas().crear_mesa(datos, _sede_administrativa(datos), _actor_id())
        ), 201
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@mesas_bp.route("/<int:mesa_id>", methods=["PUT"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("mesas/actualizar.yml"))
def actualizar_mesa(mesa_id):
    datos, error = _validar(MesaUpdateSchema(partial=True), request.get_json() or {})
    if error:
        return error
    try:
        return jsonify(
            crear_servicio_reservas().actualizar_mesa(
                mesa_id, datos, alcance_sede_actual(), _actor_id()
            )
        ), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@mesas_bp.route("/<int:mesa_id>/estado", methods=["PATCH"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("mesas/estado.yml"))
def cambiar_estado_mesa(mesa_id):
    datos, error = _validar(MesaEstadoSchema(), request.get_json() or {})
    if error:
        return error
    try:
        crear_servicio_reservas().cambiar_estado_mesa(
            mesa_id, datos["activo"], alcance_sede_actual(), _actor_id()
        )
        return jsonify({"message": "Estado actualizado"}), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("/disponibilidad", methods=["GET"])
@swag_from(ruta_openapi("reservas/disponibilidad.yml"))
def disponibilidad():
    params = {
        "sede_id": request.args.get("sede_id", type=int),
        "fecha": request.args.get("fecha"),
        "hora": request.args.get("hora") or None,
        "tipo_ocasion": request.args.get("tipo_ocasion"),
        "num_personas": request.args.get("num_personas", type=int),
    }
    if params["sede_id"] is None:
        return jsonify({"error": "Debe indicar la sede.", "campo": "sede_id"}), 400
    datos, error = _validar(ReservaDisponibilidadSchema(), params)
    if error:
        return error
    try:
        resultado = crear_servicio_reservas().consultar_disponibilidad(
            datos["sede_id"],
            datos["fecha"],
            datos["tipo_ocasion"],
            datos["num_personas"],
            datos.get("hora"),
        )
        return jsonify(resultado), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("", methods=["POST"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("reservas/crear.yml"))
def crear_reserva():
    """Reserva de un invitado (recibe `token_seguimiento` una sola vez) o de un cliente registrado."""
    cuerpo = request.get_json() or {}
    if not cuerpo.get("sede_id"):
        return jsonify({"error": "Debe indicar la sede.", "campo": "sede_id"}), 400
    usuario_id = _usuario_cliente_id()
    esquema = ReservaCreateRegistradoSchema() if usuario_id else ReservaCreateSchema()
    datos, error = _validar(esquema, cuerpo)
    if error:
        return error
    try:
        creada = crear_servicio_reservas().crear_reserva(
            datos, usuario_id=usuario_id, emitir_token=usuario_id is None
        )
        return jsonify(creada), 201
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("/mis-reservas", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("reservas/mis_reservas.yml"))
def mis_reservas():
    """Reservas del cliente registrado (más recientes primero)."""
    pagina = max(request.args.get("pagina", 1, type=int), 1)
    por_pagina = min(max(request.args.get("por_pagina", 10, type=int), 1), 50)
    return jsonify(
        crear_servicio_reservas().listar_mis_reservas(int(get_jwt_identity()), pagina, por_pagina)
    ), 200


@reservas_bp.route("/codigo/<codigo>", methods=["GET"])
@limiter.limit(_limite_acceso)
@jwt_required(optional=True)
@swag_from(ruta_openapi("reservas/consultar_por_codigo.yml"))
def consultar_reserva_por_codigo(codigo):
    """El dueño (JWT) o el invitado (cabecera X-Reserva-Token) consulta su reserva; si no, 404."""
    try:
        return jsonify(crear_servicio_reservas().consultar_reserva(codigo, _credencial())), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("/codigo/<codigo>/cancelar", methods=["POST"])
@limiter.limit(_limite_acceso)
@jwt_required(optional=True)
@swag_from(ruta_openapi("reservas/cancelar_del_dueno.yml"))
def cancelar_reserva_del_dueno(codigo):
    try:
        crear_servicio_reservas().cancelar_reserva(codigo, _credencial())
        return jsonify({"message": "Reserva cancelada correctamente"}), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE", "MOZO")
@swag_from(ruta_openapi("reservas/listar.yml"))
def listar_reservas():
    fecha_str = request.args.get("fecha")
    try:
        fecha = date.fromisoformat(fecha_str) if fecha_str else None
    except ValueError:
        return jsonify({"error": "La fecha debe tener el formato AAAA-MM-DD.", "codigo": "FECHA_INVALIDA"}), 422
    return jsonify(
        crear_servicio_reservas().listar_reservas(
            fecha=fecha,
            estado=request.args.get("estado"),
            sede_id=alcance_sede_actual(),
        )
    ), 200


def _fecha_opcional(nombre):
    texto = request.args.get(nombre)
    if not texto:
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError as error:
        raise ErrorReglaReserva("La fecha debe tener el formato AAAA-MM-DD.", 422, campo=nombre, codigo="FECHA_INVALIDA") from error


@reservas_bp.route("/agenda", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("reservas/agenda.yml"))
def agenda_reservas():
    """
    GET /api/reservas/agenda — Reservas de la sede de cualquier día (RF-RES-08), paginadas y ordenadas en el servidor.

    Filtros: `desde`, `hasta` (AAAA-MM-DD), `estado`, `q` (código o nombre) y `anteriores=1`. Sin filtros de fecha lista desde hoy
    en adelante (fecha y hora ascendente, canceladas al final de su día); con `anteriores` las pasadas, la más reciente primero.
    Un ADMIN_SEDE queda forzado a su sede; `sede_id` solo lo usa SUPER_ADMIN. Siempre responde `{items, total, page, page_size, pages}`.
    """
    alcance = alcance_sede_actual()
    sede_id = alcance if alcance is not None else request.args.get("sede_id", type=int)
    try:
        return jsonify(
            crear_servicio_reservas().listar_agenda(
                sede_id,
                desde=_fecha_opcional("desde"),
                hasta=_fecha_opcional("hasta"),
                anteriores=request.args.get("anteriores", "").lower() in ("1", "true"),
                estado=request.args.get("estado") or None,
                busqueda=(request.args.get("q") or "")[:60],
                paginacion=paginacion_solicitada(
                    request.args.get("page", type=int) or 1, request.args.get("page_size", type=int)
                ),
            )
        ), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("/<int:reserva_id>", methods=["GET"])
@staff_requerido
@swag_from(ruta_openapi("reservas/obtener.yml"))
def obtener_reserva(reserva_id):
    try:
        return jsonify(
            crear_servicio_reservas().obtener_reserva(
                reserva_id, alcance_sede_actual()
            )
        ), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("/<int:reserva_id>/estado", methods=["PATCH"])
@staff_requerido
@swag_from(ruta_openapi("reservas/estado.yml"))
def actualizar_estado_reserva(reserva_id):
    datos, error = _validar(ReservaEstadoSchema(), request.get_json() or {})
    if error:
        return error
    try:
        return jsonify(
            crear_servicio_reservas().actualizar_estado_reserva(
                reserva_id, datos["estado"], alcance_sede_actual()
            )
        ), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("/<int:reserva_id>/asistio", methods=["POST"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE", "MOZO")
@swag_from(ruta_openapi("reservas/asistio.yml"))
def marcar_asistio(reserva_id):
    """HU-39: el cliente llegó; la mesa pasa a Ocupada."""
    try:
        return jsonify(
            crear_servicio_reservas().marcar_asistio(reserva_id, alcance_sede_actual())
        ), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("/<int:reserva_id>/no-show", methods=["POST"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE", "MOZO")
@swag_from(ruta_openapi("reservas/no_show.yml"))
def marcar_no_show(reserva_id):
    """HU-39: el cliente no llegó; la reserva se cancela."""
    try:
        return jsonify(
            crear_servicio_reservas().marcar_no_show(reserva_id, alcance_sede_actual())
        ), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)


@reservas_bp.route("/cancelar", methods=["POST"])
@limiter.limit(_limite_acceso)
@jwt_required(optional=True)
@swag_from(ruta_openapi("reservas/cancelar_por_codigo.yml"))
def cancelar_reserva():
    """Cancelación por código. Reservas antiguas: solo el código; nuevas: token del invitado o JWT del dueño."""
    datos, error = _validar(ReservaCancelarSchema(), request.get_json() or {})
    if error:
        return error
    try:
        crear_servicio_reservas().cancelar_reserva_por_codigo(
            datos["codigo_confirmacion"], _credencial()
        )
        return jsonify({"message": "Reserva cancelada correctamente"}), 200
    except ErrorReglaReserva as error_regla:
        return _manejar_error(error_regla)
