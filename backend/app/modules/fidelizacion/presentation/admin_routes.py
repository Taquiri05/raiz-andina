"""Rutas del Súper Administrador: catálogo de cupones y niveles (HU-43, RF-FID-05)."""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.modules.fidelizacion.bootstrap import crear_servicio_fidelizacion
from app.modules.fidelizacion.domain.reglas import ErrorFidelizacion
from app.utils.decorators import rol_requerido
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

from .routes import error_fidelizacion
from .schemas import ItemCatalogoSchema, NivelesSchema

bp = Blueprint("fidelizacion_admin", __name__, url_prefix="/api/admin/fidelizacion")


def _cargar(schema, *, parcial=False):
    try:
        return schema.load(request.get_json(silent=True) or {}, partial=parcial), None
    except ValidationError as error:
        return None, (jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400)


@bp.route("/catalogo", methods=["GET"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("fidelizacion/admin_catalogo.yml"))
def listar_catalogo():
    return jsonify(crear_servicio_fidelizacion().catalogo_admin()), 200


@bp.route("/catalogo", methods=["POST"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("fidelizacion/admin_crear.yml"))
def crear_item():
    datos, error = _cargar(ItemCatalogoSchema())
    if error:
        return error
    try:
        return jsonify(crear_servicio_fidelizacion().crear_item(datos, int(get_jwt_identity()))), 201
    except ErrorFidelizacion as exc:
        return error_fidelizacion(exc)


@bp.route("/catalogo/<int:catalogo_id>", methods=["PUT"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("fidelizacion/admin_editar.yml"))
def editar_item(catalogo_id):
    datos, error = _cargar(ItemCatalogoSchema(), parcial=True)
    if error:
        return error
    try:
        return jsonify(
            crear_servicio_fidelizacion().editar_item(catalogo_id, datos, int(get_jwt_identity()))
        ), 200
    except ErrorFidelizacion as exc:
        return error_fidelizacion(exc)


@bp.route("/catalogo/<int:catalogo_id>/estado", methods=["PATCH"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("fidelizacion/admin_estado.yml"))
def cambiar_estado_item(catalogo_id):
    cuerpo = request.get_json(silent=True) or {}
    if not isinstance(cuerpo.get("activo"), bool):
        return jsonify({"error": "El campo 'activo' es obligatorio y debe ser verdadero o falso.", "campo": "activo"}), 400
    try:
        return jsonify(
            crear_servicio_fidelizacion().editar_item(catalogo_id, {"activo": cuerpo["activo"]}, int(get_jwt_identity()))
        ), 200
    except ErrorFidelizacion as exc:
        return error_fidelizacion(exc)


@bp.route("/niveles", methods=["GET"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("fidelizacion/admin_niveles.yml"))
def obtener_niveles():
    return jsonify(crear_servicio_fidelizacion().obtener_niveles()), 200


@bp.route("/niveles", methods=["PUT"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("fidelizacion/admin_actualizar_niveles.yml"))
def actualizar_niveles():
    datos, error = _cargar(NivelesSchema(), parcial=True)
    if error:
        return error
    try:
        return jsonify(crear_servicio_fidelizacion().actualizar_niveles(datos, int(get_jwt_identity()))), 200
    except ErrorFidelizacion as exc:
        return error_fidelizacion(exc)
