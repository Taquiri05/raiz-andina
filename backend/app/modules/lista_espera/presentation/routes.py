"""Rutas HTTP de la lista de espera: /api/reservas/lista-espera (HU-38)."""
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required
from marshmallow import ValidationError

from app.modules.lista_espera.application.service import CredencialEntrada
from app.modules.lista_espera.bootstrap import crear_servicio_lista_espera, obtener_limiter
from app.modules.lista_espera.domain.reglas import ErrorListaEspera
from app.utils.decorators import rol_requerido
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

from .schemas import InscribirInvitadoSchema, InscribirRegistradoSchema

limiter = obtener_limiter()
bp = Blueprint("lista_espera", __name__, url_prefix="/api/reservas/lista-espera")


def _limite():
    return current_app.config["RATELIMIT_LISTA_ESPERA"]


def _responder(error: ErrorListaEspera):
    cuerpo = {"error": error.mensaje, "codigo": error.codigo}
    if error.campo:
        cuerpo["campo"] = error.campo
    return jsonify(cuerpo), error.status_code


def _usuario_cliente_id() -> int | None:
    """Id del cliente según el JWT (nunca del cuerpo); el personal no es dueño de entradas."""
    identidad = get_jwt_identity()
    if identidad and get_jwt().get("rol") == "CLIENTE":
        return int(identidad)
    return None


def _credencial() -> CredencialEntrada:
    return CredencialEntrada(
        usuario_id=_usuario_cliente_id(), token=request.headers.get("X-Reserva-Token")
    )


@bp.route("", methods=["POST"])
@limiter.limit(_limite)
@jwt_required(optional=True)
@swag_from(ruta_openapi("lista_espera/inscribir.yml"))
def inscribir():
    """Registrado (JWT) o invitado (nombre y contacto; el token se devuelve UNA sola vez)."""
    usuario_id = _usuario_cliente_id()
    esquema = InscribirRegistradoSchema() if usuario_id else InscribirInvitadoSchema()
    try:
        datos = esquema.load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        return jsonify(crear_servicio_lista_espera().inscribir(datos, usuario_id=usuario_id)), 201
    except ErrorListaEspera as error:
        return _responder(error)


@bp.route("/mias", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("lista_espera/mias.yml"))
def mias():
    """Entradas activas (ESPERANDO o NOTIFICADO) del cliente registrado."""
    return jsonify({"entradas": crear_servicio_lista_espera().listar_mias(int(get_jwt_identity()))}), 200


@bp.route("/<int:entrada_id>", methods=["GET"])
@limiter.limit(_limite)
@jwt_required(optional=True)
@swag_from(ruta_openapi("lista_espera/consultar.yml"))
def consultar(entrada_id):
    try:
        return jsonify(crear_servicio_lista_espera().obtener(entrada_id, _credencial())), 200
    except ErrorListaEspera as error:
        return _responder(error)


@bp.route("/<int:entrada_id>/cancelar", methods=["POST"])
@limiter.limit(_limite)
@jwt_required(optional=True)
@swag_from(ruta_openapi("lista_espera/cancelar.yml"))
def cancelar(entrada_id):
    try:
        return jsonify(crear_servicio_lista_espera().cancelar(entrada_id, _credencial())), 200
    except ErrorListaEspera as error:
        return _responder(error)
