"""Rutas de sesión y perfil, compatibles con /api/auth."""
from flask import Blueprint, current_app, jsonify, request
from flasgger import swag_from
from flask_jwt_extended import decode_token, get_jwt, get_jwt_identity, jwt_required
from marshmallow import ValidationError

from app.core.presentation.openapi import ruta_openapi
from app.modules.autenticacion.bootstrap import crear_servicio_autenticacion, obtener_limiter
from app.modules.autenticacion.domain.reglas import ErrorAutenticacion

from .schemas import CambiarPasswordSchema, LoginSchema, RecuperarPasswordSchema, RegistroClienteSchema, RestablecerPasswordSchema

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
limiter = obtener_limiter()


@bp.after_request
def impedir_cache_de_sesion(respuesta):
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


def _manejar_error(error: ErrorAutenticacion):
    respuesta = {"error": error.mensaje}
    if error.campo:
        respuesta["campo"] = error.campo
    return jsonify(respuesta), error.status_code


@bp.route("/registro", methods=["POST"])
@swag_from(ruta_openapi("auth/registro.yml"))
def registro():
    try:
        datos = RegistroClienteSchema().load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        return jsonify(crear_servicio_autenticacion().registrar_cliente(datos)), 201
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/login", methods=["POST"])
@limiter.limit(lambda: current_app.config["RATELIMIT_LOGIN"])
@swag_from(ruta_openapi("auth/login.yml"))
def login():
    try:
        datos = LoginSchema().load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        return jsonify(crear_servicio_autenticacion().autenticar_usuario(datos["email"], datos["password"])), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/recuperar", methods=["POST"])
@limiter.limit(lambda: current_app.config["RATELIMIT_RECUPERAR"])
@swag_from(ruta_openapi("auth/recuperar.yml"))
def recuperar():
    try:
        datos = RecuperarPasswordSchema().load(request.get_json(silent=True) or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    crear_servicio_autenticacion().solicitar_recuperacion(datos["email"])
    return jsonify({"message": "Si el correo está registrado, te enviamos un enlace para restablecer tu contraseña."}), 200


@bp.route("/restablecer", methods=["POST"])
@swag_from(ruta_openapi("auth/restablecer.yml"))
def restablecer():
    try:
        datos = RestablecerPasswordSchema().load(request.get_json(silent=True) or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        crear_servicio_autenticacion().restablecer_password(datos["token"], datos["nueva_password"])
        return jsonify({"message": "Contraseña restablecida. Ya puedes iniciar sesión."}), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
@swag_from(ruta_openapi("auth/refresh.yml"))
def refresh():
    try:
        return jsonify(crear_servicio_autenticacion().refrescar_token(int(get_jwt_identity()))), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/logout", methods=["POST"])
@jwt_required()
@swag_from(ruta_openapi("auth/logout.yml"))
def logout():
    servicio = crear_servicio_autenticacion()
    claims = get_jwt()
    servicio.cerrar_sesion(claims["jti"], claims["exp"])
    refresh_token = (request.get_json(silent=True) or {}).get("refresh_token")
    if refresh_token:
        try:
            refresh_claims = decode_token(refresh_token)
            if refresh_claims.get("type") == "refresh" and refresh_claims.get("sub") == claims["sub"]:
                servicio.cerrar_sesion(refresh_claims["jti"], refresh_claims["exp"])
        except Exception:
            pass
    return jsonify({"message": "Sesión cerrada correctamente"}), 200


@bp.route("/cambiar-password", methods=["PUT"])
@jwt_required()
@swag_from(ruta_openapi("auth/cambiar_password.yml"))
def cambiar_password():
    try:
        datos = CambiarPasswordSchema().load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        crear_servicio_autenticacion().cambiar_password(int(get_jwt_identity()), datos["password_actual"], datos["password_nueva"])
        return jsonify({"message": "Contraseña actualizada"}), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)


@bp.route("/perfil", methods=["GET"])
@jwt_required()
@swag_from(ruta_openapi("auth/perfil.yml"))
def perfil():
    try:
        return jsonify(crear_servicio_autenticacion().obtener_perfil(int(get_jwt_identity()))), 200
    except ErrorAutenticacion as error:
        return _manejar_error(error)
