"""Rutas públicas y administrativas de sedes."""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.modules.sedes.bootstrap import crear_servicio_sedes
from app.modules.sedes.domain.configuracion import ErrorReglaSedes
from app.utils.decorators import alcance_sede_actual, rol_requerido
from app.utils.exceptions import ServiceError
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

from .schemas import SedeCreateSchema, SedeEstadoSchema, SedeUpdateSchema

bp = Blueprint("sedes", __name__)


def _manejar_error(error: ErrorReglaSedes):
    respuesta = {"error": error.mensaje}
    if error.campo:
        respuesta["campo"] = error.campo
    return jsonify(respuesta), error.status_code


@bp.route("/api/sedes", methods=["GET"])
@swag_from(ruta_openapi("sedes/listar.yml"))
def listar_sedes():
    return jsonify(crear_servicio_sedes().listar_sedes_activas()), 200


@bp.route("/api/sedes/admin", methods=["GET"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("sedes/listar_admin.yml"))
def listar_sedes_admin():
    return jsonify(crear_servicio_sedes().listar_sedes_admin()), 200


@bp.route("/api/sedes", methods=["POST"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("sedes/crear.yml"))
def crear_sede():
    try:
        datos = SedeCreateSchema().load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        sede = crear_servicio_sedes().crear_sede(datos, actor_id=int(get_jwt_identity()))
        return jsonify(sede), 201
    except ErrorReglaSedes as error:
        return _manejar_error(error)


@bp.route("/api/sedes/<int:sede_id>", methods=["PUT"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("sedes/actualizar.yml"))
def actualizar_sede(sede_id):
    try:
        datos = SedeUpdateSchema().load(request.get_json() or {}, partial=True)
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        sede = crear_servicio_sedes().actualizar_sede(
            sede_id, datos, actor_id=int(get_jwt_identity())
        )
        return jsonify(sede), 200
    except ErrorReglaSedes as error:
        return _manejar_error(error)


def _error_portada(error):
    """Formato común de errores nuevos: `{"error", "codigo"}` (+ `campo` si aplica)."""
    if isinstance(error, ServiceError):
        mensaje, estado, campo, codigo = error.message, error.status_code, error.campo, "IMAGEN_INVALIDA"
    else:
        mensaje, estado, campo = error.mensaje, error.status_code, error.campo
        codigo = {404: "SEDE_NO_ENCONTRADA", 409: "LIMITE_PORTADAS", 422: "ORDEN_INVALIDO"}.get(estado, "PORTADA_ERROR")
        if estado == 404 and mensaje.startswith("Foto"):
            codigo = "PORTADA_NO_ENCONTRADA"
    cuerpo = {"error": mensaje, "codigo": codigo}
    if campo:
        cuerpo["campo"] = campo
    return jsonify(cuerpo), estado


@bp.route("/api/sedes/<int:sede_id>/portadas", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("sedes/portadas.yml"))
def listar_portadas(sede_id):
    try:
        return jsonify(crear_servicio_sedes().listar_portadas(sede_id, alcance_sede_actual())), 200
    except ErrorReglaSedes as error:
        return _error_portada(error)


@bp.route("/api/sedes/<int:sede_id>/portadas", methods=["POST"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("sedes/subir_portada.yml"))
def subir_portada(sede_id):
    """Agrega una foto a la galería (multipart, campo `imagen`; JPG/PNG/WebP, máximo 5 MB; hasta 5 fotos)."""
    try:
        fotos = crear_servicio_sedes().subir_portada(
            sede_id, request.files.get("imagen"), alcance_sede_actual(), int(get_jwt_identity())
        )
        return jsonify(fotos), 201
    except (ErrorReglaSedes, ServiceError) as error:
        return _error_portada(error)


@bp.route("/api/sedes/<int:sede_id>/portadas/orden", methods=["PATCH"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("sedes/ordenar_portadas.yml"))
def ordenar_portadas(sede_id):
    """Fija el orden de la galería: `{"ids": [...]}` con TODAS las fotos de la sede."""
    ids = (request.get_json(silent=True) or {}).get("ids")
    if not isinstance(ids, list) or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids):
        return jsonify({"error": "Datos inválidos", "codigo": "ORDEN_INVALIDO", "campo": "ids"}), 400
    try:
        return jsonify(crear_servicio_sedes().ordenar_portadas(sede_id, ids, alcance_sede_actual(), int(get_jwt_identity()))), 200
    except ErrorReglaSedes as error:
        return _error_portada(error)


@bp.route("/api/sedes/<int:sede_id>/portadas/<int:portada_id>", methods=["DELETE"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("sedes/quitar_portada.yml"))
def quitar_portada(sede_id, portada_id):
    try:
        fotos = crear_servicio_sedes().quitar_portada(sede_id, portada_id, alcance_sede_actual(), int(get_jwt_identity()))
        return jsonify(fotos), 200
    except ErrorReglaSedes as error:
        return _error_portada(error)


@bp.route("/api/sedes/<int:sede_id>/estado", methods=["PATCH"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("sedes/estado.yml"))
def cambiar_estado_sede(sede_id):
    try:
        datos = SedeEstadoSchema().load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400
    try:
        sede = crear_servicio_sedes().cambiar_estado_sede(
            sede_id, datos["activa"], actor_id=int(get_jwt_identity())
        )
        return jsonify(sede), 200
    except ErrorReglaSedes as error:
        return _manejar_error(error)
