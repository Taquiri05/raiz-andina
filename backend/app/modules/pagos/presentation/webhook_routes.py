"""Endpoint HTTP público para notificaciones de Mercado Pago."""
from flask import Blueprint, jsonify, request

from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi
from app.modules.pagos.application.service import ErrorCasoUsoPago
from app.modules.pagos.workflow_bootstrap import crear_servicio_pagos

bp = Blueprint("webhooks", __name__, url_prefix="/api/webhooks")


@bp.route("/mercadopago", methods=["POST"])
@swag_from(ruta_openapi("pagos/webhook_mercadopago.yml"))
def mercadopago_webhook():
    """Verifica firma y pago real antes de confirmar (ESC-11)."""
    payload = request.get_json(silent=True) or {}
    try:
        resultado = crear_servicio_pagos().procesar_webhook_mercadopago(
            payload, request.headers, request.args.get("data.id")
        )
        return jsonify(resultado), 200
    except ErrorCasoUsoPago as error:
        respuesta = {"error": error.mensaje}
        if error.campo:
            respuesta["campo"] = error.campo
        return jsonify(respuesta), error.status_code
