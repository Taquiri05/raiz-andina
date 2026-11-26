"""Rutas de parámetros, preservando el prefijo histórico /api/admin."""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity

from app.modules.sedes.bootstrap import crear_servicio_sedes
from app.modules.sedes.domain.configuracion import ErrorReglaSedes
from app.utils.decorators import alcance_sede_actual, rol_requerido
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

bp = Blueprint("parametros_admin", __name__, url_prefix="/api/admin")


def _manejar_error(error: ErrorReglaSedes, incluir_campo: bool = False):
    respuesta = {"error": error.mensaje}
    if incluir_campo and error.campo:
        respuesta["campo"] = error.campo
    return jsonify(respuesta), error.status_code


@bp.route("/configuracion", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("configuracion/obtener.yml"))
def obtener_configuracion():
    return jsonify(
        crear_servicio_sedes().obtener_configuracion(sede_id=alcance_sede_actual())
    ), 200


@bp.route("/configuracion", methods=["PUT"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("configuracion/actualizar.yml"))
def actualizar_configuracion():
    cuerpo = request.get_json()
    if not cuerpo:
        return jsonify({"error": "Se requiere un cuerpo JSON válido."}), 400
    try:
        crear_servicio_sedes().actualizar_configuracion(
            cuerpo, sede_id=alcance_sede_actual()
        )
        return jsonify({"message": "Configuración actualizada"}), 200
    except ErrorReglaSedes as error:
        return _manejar_error(error)


@bp.route("/parametros", methods=["GET"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("configuracion/parametros.yml"))
def listar_parametros():
    return jsonify(crear_servicio_sedes().listar_parametros()), 200


@bp.route("/parametros/<int:parametro_id>", methods=["PUT"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("configuracion/actualizar_parametro.yml"))
def actualizar_parametro(parametro_id):
    cuerpo = request.get_json(silent=True) or {}
    if "valor" not in cuerpo:
        return jsonify({"error": "Se requiere el campo valor.", "campo": "valor"}), 400
    try:
        resultado = crear_servicio_sedes().actualizar_parametro(
            parametro_id, cuerpo["valor"], actor_id=int(get_jwt_identity())
        )
        return jsonify(resultado), 200
    except ErrorReglaSedes as error:
        return _manejar_error(error, incluir_campo=True)
