"""Rutas HTTP de Fidelización para el cliente registrado (HU-41, HU-42)."""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.modules.fidelizacion.bootstrap import crear_servicio_fidelizacion
from app.modules.fidelizacion.domain.reglas import ErrorFidelizacion
from app.utils.decorators import rol_requerido
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

from .schemas import CanjeSchema, ValidarCuponSchema

bp = Blueprint("fidelizacion", __name__, url_prefix="/api/fidelizacion")


def _usuario_id() -> int:
    return int(get_jwt_identity())


def error_fidelizacion(error: ErrorFidelizacion):
    cuerpo = {"error": error.mensaje}
    if error.campo:
        cuerpo["campo"] = error.campo
    return jsonify(cuerpo), error.status_code


def _cargar(schema):
    try:
        return schema.load(request.get_json(silent=True) or {}), None
    except ValidationError as error:
        return None, (jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400)


@bp.route("/mi-cuenta", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("fidelizacion/mi_cuenta.yml"))
def mi_cuenta():
    return jsonify(crear_servicio_fidelizacion().mi_cuenta(_usuario_id())), 200


@bp.route("/movimientos", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("fidelizacion/movimientos.yml"))
def movimientos():
    return jsonify(
        crear_servicio_fidelizacion().movimientos(
            _usuario_id(),
            request.args.get("pagina", 1, type=int),
            request.args.get("por_pagina", 10, type=int),
        )
    ), 200


@bp.route("/catalogo", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("fidelizacion/catalogo.yml"))
def catalogo():
    return jsonify(crear_servicio_fidelizacion().catalogo_para_cliente(_usuario_id())), 200


@bp.route("/canjes", methods=["POST"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("fidelizacion/canjear.yml"))
def canjear():
    datos, error = _cargar(CanjeSchema())
    if error:
        return error
    try:
        return jsonify(crear_servicio_fidelizacion().canjear(_usuario_id(), datos["catalogo_id"])), 201
    except ErrorFidelizacion as exc:
        return error_fidelizacion(exc)


@bp.route("/cupones", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("fidelizacion/cupones.yml"))
def cupones():
    try:
        return jsonify(
            crear_servicio_fidelizacion().cupones(_usuario_id(), request.args.get("estado"))
        ), 200
    except ErrorFidelizacion as exc:
        return error_fidelizacion(exc)


@bp.route("/cupones/validar", methods=["POST"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("fidelizacion/validar_cupon.yml"))
def validar_cupon():
    datos, error = _cargar(ValidarCuponSchema())
    if error:
        return error
    try:
        return jsonify(
            crear_servicio_fidelizacion().validar_cupon(_usuario_id(), datos["codigo"], datos["subtotal"])
        ), 200
    except ErrorFidelizacion as exc:
        return error_fidelizacion(exc)
