"""Rutas administrativas de usuarios, compatibles con /api/usuarios."""
from flask import Blueprint, jsonify, request
from flasgger import swag_from
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.core.presentation.openapi import ruta_openapi
from app.modules.autenticacion.bootstrap import crear_servicio_autenticacion
from app.modules.autenticacion.domain.reglas import ErrorAutenticacion

from .schemas import CambiarSedeSchema, UsuarioCreateSchema, UsuarioUpdateSchema
from .security import rol_requerido

bp = Blueprint("usuarios", __name__, url_prefix="/api/usuarios")


def _manejar_error(error: ErrorAutenticacion):
    respuesta = {"error": error.mensaje}
    if error.campo:
        respuesta["campo"] = error.campo
    if error.codigo:
        respuesta["codigo"] = error.codigo
    if error.detalle:
        respuesta["detalle"] = error.detalle
    return jsonify(respuesta), error.status_code


@bp.route("", methods=["GET"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("usuarios/listar.yml"))
def listar():
    return jsonify(crear_servicio_autenticacion().listar_usuarios()), 200


@bp.route("", methods=["POST"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("usuarios/crear.yml"))
def crear():
    try:
        datos = UsuarioCreateSchema().load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        return jsonify(crear_servicio_autenticacion().crear_usuario(datos, int(get_jwt_identity()))), 201
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/<int:usuario_id>", methods=["GET"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("usuarios/obtener.yml"))
def obtener(usuario_id):
    try:
        return jsonify(crear_servicio_autenticacion().obtener_usuario_por_id(usuario_id)), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/<int:usuario_id>", methods=["PUT"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("usuarios/actualizar.yml"))
def actualizar(usuario_id):
    try:
        datos = UsuarioUpdateSchema().load(request.get_json() or {}, partial=True)
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    confirmar = bool(datos.pop("confirmar_sin_admin", False))
    if not datos:
        return jsonify({"error": "No se enviaron datos para actualizar."}), 400
    try:
        return jsonify(
            crear_servicio_autenticacion().actualizar_usuario(usuario_id, datos, int(get_jwt_identity()), confirmar)
        ), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/<int:usuario_id>/estado", methods=["PATCH"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("usuarios/cambiar_estado.yml"))
def cambiar_estado(usuario_id):
    cuerpo = request.get_json() or {}
    if "activo" not in cuerpo:
        return jsonify({"error": "El campo 'activo' es obligatorio."}), 400
    try:
        crear_servicio_autenticacion().cambiar_estado_usuario(
            usuario_id, bool(cuerpo["activo"]), int(get_jwt_identity()), cuerpo.get("confirmar_sin_admin") is True,
        )
        return jsonify({"message": "Estado actualizado"}), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/<int:usuario_id>/sede", methods=["POST"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("usuarios/cambiar_sede.yml"))
def cambiar_sede(usuario_id):
    """Mueve la cuenta a otra sede activa; cierra sus sesiones. 409 si tiene trabajo en curso o deja la sede sin admin."""
    try:
        datos = CambiarSedeSchema().load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        usuario = crear_servicio_autenticacion().cambiar_sede_usuario(
            usuario_id, datos["sede_id"], int(get_jwt_identity()), datos["confirmar_sin_admin"],
        )
        return jsonify({**usuario, "sesiones_cerradas": True}), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/<int:usuario_id>/restablecer-password", methods=["POST"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("usuarios/restablecer_password.yml"))
def restablecer_password(usuario_id):
    """Envía el enlace de recuperación al correo de la cuenta. Nunca devuelve una contraseña."""
    try:
        return jsonify(crear_servicio_autenticacion().restablecer_password_usuario(usuario_id, int(get_jwt_identity()))), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)
