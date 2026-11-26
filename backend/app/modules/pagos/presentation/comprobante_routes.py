"""Rutas del comprobante digital de pago (HU-29): JSON y PDF de /api/pedidos/{id}/comprobante."""
from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from app.modules.pagos.application.comprobante import CredencialesPedido
from app.modules.pagos.comprobante_bootstrap import crear_servicio_comprobantes
from app.modules.pagos.domain.comprobante import ErrorComprobante
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

bp = Blueprint("comprobantes", __name__, url_prefix="/api/pedidos")


def _credenciales() -> CredencialesPedido:
    identidad = get_jwt_identity()
    claims = get_jwt() if identidad else {}
    return CredencialesPedido(
        usuario_id=int(identidad) if identidad else None,
        rol=claims.get("rol"),
        sede_id=claims.get("sede_id"),
        token_seguimiento=request.headers.get("X-Seguimiento-Token"),
    )


def _no_disponible(error: ErrorComprobante):
    return jsonify({"error": error.mensaje, "codigo": error.codigo}), error.status_code


@bp.route("/<int:pedido_id>/comprobante", methods=["GET"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("comprobantes/obtener.yml"))
def obtener_comprobante(pedido_id: int):
    try:
        comprobante = crear_servicio_comprobantes().obtener(pedido_id, _credenciales())
    except ErrorComprobante as error:
        return _no_disponible(error)
    return jsonify(comprobante.a_dict()), 200


@bp.route("/<int:pedido_id>/comprobante.pdf", methods=["GET"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("comprobantes/pdf.yml"))
def descargar_comprobante_pdf(pedido_id: int):
    try:
        nombre, contenido = crear_servicio_comprobantes().obtener_pdf(pedido_id, _credenciales())
    except ErrorComprobante as error:
        return _no_disponible(error)
    return Response(
        contenido,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"', "Cache-Control": "no-store"},
    )
