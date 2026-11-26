"""Rutas de soporte exclusivas de desarrollo/pruebas — /api/dev."""
from flask import Blueprint, jsonify, request

from app.core.domain.soporte import ErrorSoporteDesarrollo
from app.core.soporte import crear_servicio_soporte_desarrollo
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

bp = Blueprint("dev", __name__, url_prefix="/api/dev")


@bp.route("/pedidos/<int:pedido_id>/confirmar-pago", methods=["POST"])
@swag_from(ruta_openapi("dev/confirmar_pago.yml"))
def forzar_pago_confirmado(pedido_id):
    """Confirma un pago de prueba por el caso de uso de soporte."""
    try:
        return jsonify(crear_servicio_soporte_desarrollo().confirmar_pago(pedido_id)), 200
    except ErrorSoporteDesarrollo as error:
        return jsonify({"error": error.mensaje}), error.status_code


@bp.route("/correos/ultimo", methods=["GET"])
@swag_from(ruta_openapi("dev/ultimo_correo.yml"))
def ultimo_correo():
    """Consulta el buzón de desarrollo sin conocer el adaptador de correo."""
    destinatario = request.args.get("destinatario", "").strip()
    if not destinatario:
        return jsonify({"error": "Falta el parámetro destinatario."}), 400
    correo = crear_servicio_soporte_desarrollo().obtener_ultimo_correo(destinatario)
    if not correo:
        return jsonify({"error": "No hay correos para ese destinatario."}), 404
    return jsonify(correo), 200


@bp.route("/pedidos/<int:pedido_id>/envejecer", methods=["POST"])
@swag_from(ruta_openapi("dev/envejecer_pedido.yml"))
def envejecer_pedido(pedido_id):
    """Retrocede el reloj de espera de un pedido (solo desarrollo y pruebas)."""
    minutos = (request.get_json(silent=True) or {}).get("minutos")
    if not isinstance(minutos, int) or isinstance(minutos, bool) or not 0 < minutos <= 1440:
        return jsonify({"error": "minutos debe ser un entero entre 1 y 1440."}), 400
    try:
        return jsonify(crear_servicio_soporte_desarrollo().envejecer_pedido(pedido_id, minutos)), 200
    except ErrorSoporteDesarrollo as error:
        return jsonify({"error": error.mensaje}), error.status_code


@bp.route("/alertas-demora/ejecutar", methods=["POST"])
@swag_from(ruta_openapi("dev/ejecutar_alertas.yml"))
def ejecutar_alerta_demora():
    """Corre una vez la tarea periódica sin esperar al scheduler."""
    emitidas = crear_servicio_soporte_desarrollo().ejecutar_alerta_demora()
    return jsonify({"emitidas": emitidas}), 200
