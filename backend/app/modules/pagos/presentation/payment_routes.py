"""Endpoint HTTP para crear intentos de pago."""
from flask import Blueprint, jsonify, request
from flasgger import swag_from
from flask_jwt_extended import get_jwt_identity, jwt_required
from marshmallow import ValidationError

from app.core.presentation.openapi import ruta_openapi
from app.modules.pagos.application.service import ErrorCasoUsoPago
from app.modules.pagos.presentation.schemas import PagoCreateSchema
from app.modules.pagos.workflow_bootstrap import crear_servicio_pagos

bp = Blueprint("pagos", __name__, url_prefix="/api/pedidos")


@bp.route("/<int:pedido_id>/pagos", methods=["POST"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("pagos/crear_pago.yml"))
def crear_pago(pedido_id: int):
    """POST /api/pedidos/:id/pagos — conserva el contrato RF-PAG-01."""
    try:
        datos = PagoCreateSchema().load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400

    identidad = get_jwt_identity()
    usuario_id = int(identidad) if identidad else None
    try:
        resultado = crear_servicio_pagos().crear_intento_pago(
            pedido_id, datos, usuario_id=usuario_id,
            token_seguimiento=request.headers.get("X-Seguimiento-Token"),
        )
        return jsonify(resultado), 201, {"Cache-Control": "no-store"}
    except ErrorCasoUsoPago as error:
        respuesta = {"error": error.mensaje}
        if error.codigo:
            respuesta["codigo"] = error.codigo
        if error.campo:
            respuesta["campo"] = error.campo
        return jsonify(respuesta), error.status_code


@bp.route("/<int:pedido_id>/pagos/instrucciones", methods=["GET"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("pagos/instrucciones.yml"))
def instrucciones_pago(pedido_id: int):
    identidad = get_jwt_identity()
    try:
        datos = crear_servicio_pagos().instrucciones_pendientes(
            pedido_id, usuario_id=int(identidad) if identidad else None,
            token_seguimiento=request.headers.get("X-Seguimiento-Token"),
        )
        return jsonify(datos), 200, {"Cache-Control": "no-store"}
    except ErrorCasoUsoPago as error:
        return jsonify({"error": error.mensaje, "codigo": error.codigo}), error.status_code
