"""Rutas HTTP de Inventario, sin reglas de negocio ni acceso a modelos."""
from datetime import date, datetime, time

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.modules.inventario.application import ErrorCasoUsoInventario
from app.modules.inventario.bootstrap import crear_servicio_inventario
from app.modules.inventario.domain import TIPOS_MOVIMIENTO, catalogo_como_dict
from app.modules.inventario.presentation.schemas import AjusteSchema, DesdeCartaSchema, InsumoCreateSchema, InsumosLoteSchema, InsumoUpdateSchema, RecetaSchema, ReposicionSchema
from app.utils.decorators import alcance_sede_actual, rol_requerido

from app.utils.exceptions import ServiceError
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

bp = Blueprint("inventario", __name__)


def _datos(schema, *, partial: bool = False):
    try:
        return schema.load(request.get_json() or {}, partial=partial), None
    except ValidationError as error:
        return None, (jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400)


def _error(error: ErrorCasoUsoInventario | ServiceError):
    mensaje = getattr(error, "mensaje", None)
    respuesta = {"error": mensaje if mensaje is not None else error.message}
    if error.campo:
        respuesta["campo"] = error.campo
    return jsonify(respuesta), error.status_code


def _sede_para_escritura(datos: dict) -> int | None:
    return alcance_sede_actual() if alcance_sede_actual() is not None else datos.get("sede_id")


@bp.route("/api/inventario/insumos", methods=["GET"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/listar_insumos.yml"))
def listar_insumos():
    sede_id = alcance_sede_actual() or request.args.get("sede_id", type=int)
    return jsonify(crear_servicio_inventario().listar_insumos(sede_id)), 200


@bp.route("/api/inventario/insumos", methods=["POST"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/crear_insumo.yml"))
def crear_insumo():
    datos, error = _datos(InsumoCreateSchema())
    if error:
        return error
    sede_id = _sede_para_escritura(datos)
    if sede_id is None:
        return jsonify({"error": "Debe seleccionar una sede para registrar el insumo."}), 400
    try:
        return jsonify(crear_servicio_inventario().crear_insumo(datos, sede_id, int(get_jwt_identity()))), 201
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)


@bp.route("/api/inventario/insumos/<int:insumo_id>", methods=["PUT"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/actualizar_insumo.yml"))
def actualizar_insumo(insumo_id: int):
    datos, error = _datos(InsumoUpdateSchema(), partial=True)
    if error:
        return error
    try:
        return jsonify(crear_servicio_inventario().actualizar_insumo(insumo_id, datos, alcance_sede_actual(), int(get_jwt_identity()))), 200
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)


@bp.route("/api/inventario/insumos/<int:insumo_id>/reactivar", methods=["POST"])
@rol_requerido("ADMIN_SEDE")
@swag_from(ruta_openapi("inventario/reactivar_insumo.yml"))
def reactivar_insumo(insumo_id: int):
    """Reactiva un insumo desactivado; solo el administrador de la sede dueña del insumo."""
    try:
        return jsonify(crear_servicio_inventario().reactivar_insumo(insumo_id, alcance_sede_actual(), int(get_jwt_identity()))), 200
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)


@bp.route("/api/inventario/insumos/<int:insumo_id>/reposiciones", methods=["POST"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/reponer_insumo.yml"))
def reponer_insumo(insumo_id: int):
    datos, error = _datos(ReposicionSchema())
    if error:
        return error
    try:
        return jsonify(crear_servicio_inventario().registrar_reposicion(insumo_id, datos["cantidad"], datos.get("motivo"), alcance_sede_actual(), int(get_jwt_identity()), datos.get("costo_unitario"))), 201
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)


@bp.route("/api/inventario/insumos/<int:insumo_id>/ajustes", methods=["POST"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/ajustar_insumo.yml"))
def ajustar_insumo(insumo_id: int):
    datos, error = _datos(AjusteSchema())
    if error:
        return error
    try:
        return jsonify(crear_servicio_inventario().registrar_ajuste(insumo_id, datos["stock_actual"], datos["motivo"], alcance_sede_actual(), int(get_jwt_identity()))), 201
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)


def _filtros_movimientos():
    """Filtros comunes del listado y del resumen: tipo, insumo, periodo (ISO) y código de pedido."""
    tipo = request.args.get("tipo")
    if tipo and tipo not in TIPOS_MOVIMIENTO:
        return None, (jsonify({"error": "Tipo de movimiento inválido."}), 400)
    try:
        fecha_desde = datetime.fromisoformat(request.args["fecha_desde"]) if request.args.get("fecha_desde") else None
        fecha_hasta = datetime.combine(datetime.fromisoformat(request.args["fecha_hasta"]).date(), time.max) if request.args.get("fecha_hasta") else None
    except ValueError:
        return None, (jsonify({"error": "Las fechas deben tener formato ISO YYYY-MM-DD."}), 400)
    return {
        "insumo_id": request.args.get("insumo_id", type=int), "tipo": tipo,
        "fecha_desde": fecha_desde, "fecha_hasta": fecha_hasta,
        "codigo": (request.args.get("codigo") or "")[:30],
        "pagina": request.args.get("pagina", 1, type=int), "por_pagina": request.args.get("por_pagina", 20, type=int),
    }, None


@bp.route("/api/inventario/movimientos", methods=["GET"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/listar_movimientos.yml"))
def listar_movimientos():
    filtros, error = _filtros_movimientos()
    if error:
        return error
    return jsonify(crear_servicio_inventario().listar_movimientos(filtros, alcance_sede_actual() or request.args.get("sede_id", type=int))), 200


@bp.route("/api/inventario/movimientos/resumen", methods=["GET"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/resumen_movimientos.yml"))
def resumen_movimientos():
    """Cantidad de movimientos por tipo del periodo filtrado y, si hay costos, el valor consumido."""
    filtros, error = _filtros_movimientos()
    if error:
        return error
    return jsonify(crear_servicio_inventario().resumen_movimientos(filtros, alcance_sede_actual() or request.args.get("sede_id", type=int))), 200


@bp.route("/api/inventario/kardex/excel", methods=["GET"])
@rol_requerido("ADMIN_SEDE")
@swag_from(ruta_openapi("inventario/kardex_excel.yml"))
def exportar_kardex_excel():
    """Kardex del periodo en .xlsx (4 hojas). Solo el administrador de sede y solo su sede; máximo 366 días."""
    tipo = request.args.get("tipo")
    if tipo and tipo not in TIPOS_MOVIMIENTO:
        return jsonify({"error": "Tipo de movimiento inválido."}), 400
    try:
        desde = date.fromisoformat(request.args["desde"]) if request.args.get("desde") else None
        hasta = date.fromisoformat(request.args["hasta"]) if request.args.get("hasta") else None
    except ValueError:
        return jsonify({"error": "Las fechas deben tener formato ISO YYYY-MM-DD."}), 400
    incluir = (request.args.get("incluir_desactivados") or "").lower() in ("1", "true", "si", "sí")
    filtros = {"desde": desde, "hasta": hasta, "insumo_id": request.args.get("insumo_id", type=int), "tipo": tipo, "incluir_desactivados": incluir}
    try:
        archivo = crear_servicio_inventario().exportar_kardex(filtros, alcance_sede_actual(), int(get_jwt_identity()))
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)
    respuesta = Response(archivo["contenido"], mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    respuesta.headers["Content-Disposition"] = f'attachment; filename="{archivo["nombre"]}"'
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta, 200


@bp.route("/api/inventario/productos/<int:producto_id>/receta", methods=["GET"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/obtener_receta.yml"))
def obtener_receta(producto_id: int):
    try:
        return jsonify(crear_servicio_inventario().obtener_receta(producto_id, alcance_sede_actual())), 200
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)


@bp.route("/api/inventario/productos/<int:producto_id>/receta", methods=["PUT"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/reemplazar_receta.yml"))
def reemplazar_receta(producto_id: int):
    datos, error = _datos(RecetaSchema())
    if error:
        return error
    try:
        return jsonify(crear_servicio_inventario().reemplazar_receta(producto_id, datos["ingredientes"], alcance_sede_actual(), int(get_jwt_identity()))), 200
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)


@bp.route("/api/inventario/desde-carta/productos", methods=["GET"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/desde_carta_productos.yml"))
def productos_desde_carta():
    """Productos de una categoría con su estado de control de stock (vista previa de «Agregar desde la carta»)."""
    sede_id = alcance_sede_actual() or request.args.get("sede_id", type=int)
    categoria_ids = request.args.getlist("categoria_id", type=int)
    if sede_id is None or not categoria_ids:
        return jsonify({"error": "Indica la sede y al menos una categoría."}), 400
    try:
        return jsonify(crear_servicio_inventario().listar_productos_desde_carta(categoria_ids, sede_id)), 200
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)


@bp.route("/api/inventario/desde-carta", methods=["POST"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/crear_desde_carta.yml"))
def crear_desde_carta():
    """Crea (o reutiliza) un insumo por producto elegido y su receta de 1 unidad, todo o nada."""
    datos, error = _datos(DesdeCartaSchema())
    if error:
        return error
    sede_id = _sede_para_escritura(datos)
    if sede_id is None:
        return jsonify({"error": "Debe seleccionar una sede."}), 400
    try:
        resultado = crear_servicio_inventario().crear_desde_carta(datos.get("categoria_id"), datos["items"], sede_id, int(get_jwt_identity()))
        return jsonify(resultado), 201
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)


@bp.route("/api/inventario/catalogo", methods=["GET"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/catalogo.yml"))
def catalogo_insumos():
    """Catálogo base de insumos comunes por categoría (constante del código; no hay tabla)."""
    return jsonify(catalogo_como_dict()), 200


@bp.route("/api/inventario/insumos/lote", methods=["POST"])
@rol_requerido("ADMIN_SEDE", "SUPER_ADMIN")
@swag_from(ruta_openapi("inventario/crear_lote.yml"))
def crear_insumos_lote():
    """Crea varios insumos a la vez, todo o nada, con nombre único por sede sin tildes ni mayúsculas."""
    datos, error = _datos(InsumosLoteSchema())
    if error:
        return error
    sede_id = _sede_para_escritura(datos)
    if sede_id is None:
        return jsonify({"error": "Debe seleccionar una sede para registrar los insumos."}), 400
    try:
        return jsonify(crear_servicio_inventario().crear_insumos_lote(datos["items"], sede_id, int(get_jwt_identity()))), 201
    except (ErrorCasoUsoInventario, ServiceError) as exc:
        return _error(exc)
