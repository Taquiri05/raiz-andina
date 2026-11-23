"""Ruta HTTP del tablero de cocina, compatible con /api/cocina."""
from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt

from app.modules.autenticacion.presentation.security import alcance_sede_actual, rol_requerido
from app.modules.cocina.bootstrap import crear_servicio_cocina
from app.modules.cocina.domain.tablero import ErrorCocina

bp = Blueprint("cocina", __name__, url_prefix="/api/cocina")


@bp.route("/pedidos", methods=["GET"])
@rol_requerido("COCINA", "ADMIN_SEDE", "SUPER_ADMIN")
def listar_pedidos_cocina():
    """Proyección pagada y segura de Pedidos para el tablero KDS."""
    try:
        return jsonify(
            crear_servicio_cocina().listar_tablero(
                alcance_sede_actual(), get_jwt().get("rol")
            )
        ), 200
    except ErrorCocina as error:
        return jsonify({"error": error.mensaje}), error.status_code
