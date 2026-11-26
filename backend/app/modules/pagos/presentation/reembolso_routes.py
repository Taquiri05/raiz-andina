"""POST /api/admin/pagos/{id}/reembolso (HU-30, RF-PAG-06): reembolso total por el administrador."""
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity

from app.modules.pagos.domain.reembolso import ORIGEN_ADMIN, ErrorReembolso
from app.modules.pagos.reembolso_bootstrap import crear_devolucion_manual, crear_servicio_reembolsos
from app.utils.decorators import alcance_sede_actual, rol_requerido
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

bp = Blueprint("reembolsos", __name__, url_prefix="/api/admin")


@bp.route("/pagos/<int:pago_id>/reembolso", methods=["POST"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("pagos/reembolso.yml"))
def reembolsar_pago(pago_id: int):
    cuerpo = request.get_json(silent=True) or {}
    try:
        resultado = crear_servicio_reembolsos().reembolsar(
            pago_id,
            origen=ORIGEN_ADMIN,
            usuario_id=int(get_jwt_identity()),
            sede_alcance=alcance_sede_actual(),
            motivo=cuerpo.get("motivo") if isinstance(cuerpo, dict) else None,
        )
    except ErrorReembolso as error:
        return jsonify({"error": error.mensaje, "codigo": error.codigo}), error.status_code
    return jsonify(resultado), 200


@bp.route("/pagos/<int:pago_id>/devolucion-manual", methods=["POST"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("pagos/devolucion_manual.yml"))
def registrar_devolucion_manual(pago_id: int):
    """V18: el administrador registra que devolvió el dinero por fuera de la pasarela (motivo obligatorio)."""
    cuerpo = request.get_json(silent=True) or {}
    try:
        resultado = crear_devolucion_manual().ejecutar(
            pago_id,
            usuario_id=int(get_jwt_identity()),
            sede_alcance=alcance_sede_actual(),
            motivo=cuerpo.get("motivo") if isinstance(cuerpo, dict) else None,
        )
    except ErrorReembolso as error:
        return jsonify({"error": error.mensaje, "codigo": error.codigo}), error.status_code
    return jsonify(resultado), 200
