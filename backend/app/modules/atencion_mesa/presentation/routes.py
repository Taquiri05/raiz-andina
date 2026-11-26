"""Rutas HTTP de Atención en mesa: validan, delegan y traducen errores."""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity
from marshmallow import ValidationError

from app.modules.atencion_mesa.bootstrap import crear_servicio_atencion_mesa
from app.modules.atencion_mesa.domain.reglas import Actor, ErrorAtencionMesa
from app.utils.decorators import rol_requerido
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

from .schemas import AbrirCuentaSchema, CierreCuentaSchema, PedidoMesaSchema

bp = Blueprint("atencion_mesa", __name__, url_prefix="/api")

SALON = ("MOZO", "ADMIN_SEDE")


def _actor() -> Actor:
    claims = get_jwt()
    return Actor(int(get_jwt_identity()), claims.get("rol"), claims.get("sede_id"))


def _error(error: ErrorAtencionMesa):
    cuerpo = {"error": error.mensaje, **error.datos}
    if error.campo:
        cuerpo["campo"] = error.campo
    if error.codigo:
        cuerpo["codigo"] = error.codigo
    return jsonify(cuerpo), error.status_code


def _cargar(schema, datos):
    try:
        return schema.load(datos or {}), None
    except ValidationError as error:
        return None, (jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400)


@bp.route("/mesas/salon", methods=["GET"])
@rol_requerido(*SALON)
@swag_from(ruta_openapi("salon/mesas.yml"))
def listar_mesas_salon():
    try:
        return jsonify(crear_servicio_atencion_mesa().listar_mesas(_actor())), 200
    except ErrorAtencionMesa as error:
        return _error(error)


@bp.route("/mesas/<int:mesa_id>/liberar", methods=["POST"])
@rol_requerido(*SALON)
@swag_from(ruta_openapi("salon/liberar_mesa.yml"))
def liberar_mesa(mesa_id):
    try:
        return jsonify(crear_servicio_atencion_mesa().liberar_mesa(_actor(), mesa_id)), 200
    except ErrorAtencionMesa as error:
        return _error(error)


@bp.route("/cuentas", methods=["POST"])
@rol_requerido("MOZO")
@swag_from(ruta_openapi("salon/abrir_cuenta.yml"))
def abrir_cuenta():
    datos, error = _cargar(AbrirCuentaSchema(), request.get_json(silent=True))
    if error:
        return error
    try:
        cuenta = crear_servicio_atencion_mesa().abrir_cuenta(
            _actor(), datos["mesa_id"], datos["reserva_id"], datos["confirmar_aviso_reserva"]
        )
        return jsonify(cuenta), 201
    except ErrorAtencionMesa as exc:
        return _error(exc)


@bp.route("/cuentas", methods=["GET"])
@rol_requerido(*SALON)
@swag_from(ruta_openapi("salon/listar_cuentas.yml"))
def listar_cuentas():
    try:
        return jsonify(
            crear_servicio_atencion_mesa().listar_cuentas(_actor(), request.args.get("estado"))
        ), 200
    except ErrorAtencionMesa as error:
        return _error(error)


@bp.route("/cuentas/<int:cuenta_id>", methods=["GET"])
@rol_requerido(*SALON)
@swag_from(ruta_openapi("salon/obtener_cuenta.yml"))
def obtener_cuenta(cuenta_id):
    try:
        return jsonify(crear_servicio_atencion_mesa().obtener_cuenta(_actor(), cuenta_id)), 200
    except ErrorAtencionMesa as error:
        return _error(error)


@bp.route("/cuentas/<int:cuenta_id>/pedidos", methods=["POST"])
@rol_requerido("MOZO")
@swag_from(ruta_openapi("salon/tomar_pedido.yml"))
def tomar_pedido(cuenta_id):
    datos, error = _cargar(PedidoMesaSchema(), request.get_json(silent=True))
    if error:
        return error
    try:
        pedido = crear_servicio_atencion_mesa().tomar_pedido(
            _actor(), cuenta_id, datos["items"], datos["notas"]
        )
        return jsonify(pedido), 201
    except ErrorAtencionMesa as exc:
        return _error(exc)


@bp.route("/cuentas/<int:cuenta_id>/cierre", methods=["POST"])
@rol_requerido("MOZO")
@swag_from(ruta_openapi("salon/cerrar_cuenta.yml"))
def cerrar_cuenta(cuenta_id):
    datos, error = _cargar(CierreCuentaSchema(), request.get_json(silent=True))
    if error:
        return error
    try:
        return jsonify(
            crear_servicio_atencion_mesa().cerrar_cuenta(_actor(), cuenta_id, datos["metodo"])
        ), 200
    except ErrorAtencionMesa as exc:
        return _error(exc)


@bp.route("/pedidos/<int:pedido_id>/enviar-cocina", methods=["POST"])
@rol_requerido("MOZO")
@swag_from(ruta_openapi("salon/enviar_cocina.yml"))
def enviar_a_cocina(pedido_id):
    try:
        return jsonify(crear_servicio_atencion_mesa().enviar_a_cocina(_actor(), pedido_id)), 200
    except ErrorAtencionMesa as error:
        return _error(error)


@bp.route("/pedidos/<int:pedido_id>/cancelar", methods=["POST"])
@rol_requerido("MOZO")
@swag_from(ruta_openapi("salon/cancelar_pedido.yml"))
def cancelar_pedido(pedido_id):
    try:
        return jsonify(crear_servicio_atencion_mesa().cancelar_pedido(_actor(), pedido_id)), 200
    except ErrorAtencionMesa as error:
        return _error(error)
