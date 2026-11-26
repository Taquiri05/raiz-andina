"""Rutas HTTP de solo lectura de las alertas de pedido demorado (HU-25, HU-35)."""
from flask import Blueprint, jsonify, request

from app.core.domain.paginacion import paginacion_solicitada
from app.modules.pedidos.bootstrap import crear_consulta_alertas_demora
from app.utils.decorators import alcance_sede_actual, rol_requerido
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

bp = Blueprint("alertas_demora", __name__, url_prefix="/api/admin")


@bp.route("/alertas-demora", methods=["GET"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("admin/alertas_demora.yml"))
def listar_alertas_demora():
    """Alertas del día. ADMIN_SEDE ve solo su sede; SUPER_ADMIN puede filtrar.

    Sin `page`/`page_size` conserva `{alertas, total}`; con alguno responde
    `{items, total, page, page_size, pages}` (defecto 20, máximo 100).
    """
    alcance = alcance_sede_actual()
    sede_id = alcance if alcance is not None else request.args.get("sede_id", type=int)
    paginacion = paginacion_solicitada(
        request.args.get("page", type=int), request.args.get("page_size", type=int)
    )
    resultado = crear_consulta_alertas_demora().ejecutar(sede_id, paginacion)
    if paginacion is not None:
        return jsonify(resultado), 200
    return jsonify({"alertas": resultado, "total": len(resultado)}), 200
