"""Presentación HTTP del módulo Menú; conserva las rutas públicas vigentes."""
from flask import Blueprint, jsonify, request
from flasgger import swag_from
from flask_jwt_extended import get_jwt_identity
from marshmallow import ValidationError

from app.core.presentation.openapi import ruta_openapi
from app.modules.menu.bootstrap import crear_gestion_destacados, crear_gestion_opiniones, crear_servicio_menu
from app.modules.menu.domain.destacados import ErrorDestacados
from app.schemas.carta_schema import (
    CategoriaCreateSchema,
    CategoriaOrdenSchema,
    CategoriaUpdateSchema,
    PlatilloAgotadoSchema,
    PlatilloCreateSchema,
    PlatilloEstadoSchema,
    PlatilloUpdateSchema,
)
from app.utils.decorators import alcance_sede_actual, rol_requerido
from app.utils.exceptions import ServiceError

bp = Blueprint("carta", __name__)


def _manejar_error(error: ServiceError):
    respuesta = {"error": error.message}
    if error.campo:
        respuesta["campo"] = error.campo
    return jsonify(respuesta), error.status_code


def _datos(schema, *, partial=False):
    try:
        return schema.load(request.get_json() or {}, partial=partial), None
    except ValidationError as error:
        return None, (jsonify({"error": "Datos inválidos", "detalles": error.messages}), 400)


@bp.route("/api/categorias", methods=["GET"])
@swag_from(ruta_openapi("carta/categorias.yml"))
def listar_categorias():
    return jsonify(crear_servicio_menu().listar_categorias_publicas(request.args.get("sede_id", type=int))), 200


@bp.route("/api/carta/cache-metricas", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/cache_metricas.yml"))
def obtener_metricas_cache():
    return jsonify(crear_servicio_menu().metricas_cache_carta()), 200


def _error_categoria(error: ServiceError):
    """Formato común de errores nuevos: `{"error", "codigo"}` (+ `campo`, `detalles`)."""
    cuerpo = {"error": error.message, "codigo": error.codigo or "CATEGORIA_ERROR"}
    if error.campo:
        cuerpo["campo"] = error.campo
    if error.detalles:
        cuerpo["detalles"] = error.detalles
    return jsonify(cuerpo), error.status_code


def _sede_de_categorias(pedida) -> int:
    """Sede sobre la que se opera: la del JWT para ADMIN_SEDE (ignora lo que mande); SUPER_ADMIN debe indicarla."""
    alcance = alcance_sede_actual()
    if alcance is not None:
        return alcance
    if pedida is None:
        raise ServiceError("Indica la sede (sede_id).", 422, campo="sede_id", codigo="SEDE_REQUERIDA")
    return int(pedida)


@bp.route("/api/admin/categorias", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/categorias_sede.yml"))
def listar_categorias_sede():
    """Categorías de la sede (ocultas incluidas) con su cantidad de productos."""
    try:
        sede_id = _sede_de_categorias(request.args.get("sede_id", type=int))
    except ServiceError as exc:
        return _error_categoria(exc)
    return jsonify(crear_servicio_menu().listar_categorias_admin(sede_id)), 200


@bp.route("/api/categorias", methods=["POST"])
@bp.route("/api/admin/categorias", methods=["POST"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/crear_categoria.yml"))
def crear_categoria():
    datos, error = _datos(CategoriaCreateSchema())
    if error:
        return error
    try:
        datos["sede_id"] = _sede_de_categorias(datos.get("sede_id"))
        return jsonify(crear_servicio_menu().crear_categoria(datos, int(get_jwt_identity()))), 201
    except ServiceError as exc:
        return _error_categoria(exc)


@bp.route("/api/categorias/<int:categoria_id>", methods=["PUT"])
@bp.route("/api/admin/categorias/<int:categoria_id>", methods=["PUT"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/actualizar_categoria.yml"))
def actualizar_categoria(categoria_id):
    datos, error = _datos(CategoriaUpdateSchema(), partial=True)
    if error:
        return error
    try:
        return jsonify(crear_servicio_menu().actualizar_categoria(categoria_id, datos, alcance_sede_actual(), int(get_jwt_identity()))), 200
    except ServiceError as exc:
        return _error_categoria(exc)


@bp.route("/api/admin/categorias/orden", methods=["PATCH"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/ordenar_categorias.yml"))
def ordenar_categorias():
    """Fija el orden de la carta: `{"ids": [...]}` con TODAS las categorías de la sede."""
    datos, error = _datos(CategoriaOrdenSchema())
    if error:
        return error
    try:
        sede_id = _sede_de_categorias(datos.get("sede_id"))
        return jsonify(crear_servicio_menu().ordenar_categorias(sede_id, datos["ids"], int(get_jwt_identity()))), 200
    except ServiceError as exc:
        return _error_categoria(exc)


@bp.route("/api/categorias/<int:categoria_id>", methods=["DELETE"])
@bp.route("/api/admin/categorias/<int:categoria_id>", methods=["DELETE"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/eliminar_categoria.yml"))
def eliminar_categoria(categoria_id):
    """Elimina la categoría. Con productos exige `?mover_a=<id>` (otra categoría de la misma sede)."""
    try:
        resultado = crear_servicio_menu().eliminar_categoria(
            categoria_id, alcance_sede_actual(), int(get_jwt_identity()), request.args.get("mover_a", type=int)
        )
        return jsonify({"message": "Categoría eliminada", **resultado}), 200
    except ServiceError as exc:
        return _error_categoria(exc)


@bp.route("/api/platillos", methods=["GET"])
@swag_from(ruta_openapi("carta/platillos.yml"))
def listar_platillos():
    categoria_id = request.args.get("categoria_id", type=int)
    sede_id = request.args.get("sede_id", type=int)
    activo_param = request.args.get("activo")
    activo = activo_param.lower() in ("true", "1", "yes") if activo_param is not None else True
    return jsonify(crear_servicio_menu().listar_platillos(categoria_id, activo, sede_id)), 200


@bp.route("/api/platillos", methods=["POST"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/crear_platillo.yml"))
def crear_platillo():
    datos, error = _datos(PlatilloCreateSchema())
    if error:
        return error
    try:
        return jsonify(crear_servicio_menu().crear_platillo(datos, alcance_sede_actual(), int(get_jwt_identity()))), 201
    except ServiceError as exc:
        return _manejar_error(exc)


@bp.route("/api/platillos/<int:platillo_id>", methods=["PUT"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/actualizar_platillo.yml"))
def actualizar_platillo(platillo_id):
    datos, error = _datos(PlatilloUpdateSchema(), partial=True)
    if error:
        return error
    try:
        return jsonify(crear_servicio_menu().actualizar_platillo(platillo_id, datos, alcance_sede_actual(), int(get_jwt_identity()))), 200
    except ServiceError as exc:
        return _manejar_error(exc)


@bp.route("/api/platillos/<int:platillo_id>/estado", methods=["PATCH"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/estado_platillo.yml"))
def cambiar_estado_platillo(platillo_id):
    datos, error = _datos(PlatilloEstadoSchema())
    if error:
        return error
    try:
        crear_servicio_menu().cambiar_visibilidad_platillo(platillo_id, datos["activo"], alcance_sede_actual(), int(get_jwt_identity()))
        return jsonify({"message": "Visibilidad actualizada"}), 200
    except ServiceError as exc:
        return _manejar_error(exc)


@bp.route("/api/platillos/<int:platillo_id>/agotado", methods=["PATCH"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/agotado_platillo.yml"))
def marcar_agotado_platillo(platillo_id):
    datos, error = _datos(PlatilloAgotadoSchema())
    if error:
        return error
    try:
        return jsonify(crear_servicio_menu().marcar_agotado_manual(platillo_id, datos["agotado_manual"], alcance_sede_actual(), int(get_jwt_identity()))), 200
    except ServiceError as exc:
        return _manejar_error(exc)


@bp.route("/api/platillos/<int:platillo_id>/imagen", methods=["POST"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/imagen_platillo.yml"))
def subir_imagen_platillo(platillo_id):
    try:
        platillo = crear_servicio_menu().subir_imagen_platillo(platillo_id, request.files.get("imagen"), alcance_sede_actual(), int(get_jwt_identity()))
        return jsonify(platillo), 200
    except ServiceError as exc:
        return _manejar_error(exc)


def _error_destacados(error: ErrorDestacados):
    return jsonify({"error": error.mensaje, "codigo": error.codigo}), error.status_code


@bp.route("/api/platillos/<int:platillo_id>/etiquetas", methods=["PUT"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/etiquetas_platillo.yml"))
def asignar_etiquetas_platillo(platillo_id):
    """HU-13: reemplaza el conjunto de etiquetas del producto (lista vacía = quitarlas todas)."""
    cuerpo = request.get_json(silent=True)
    try:
        resultado = crear_gestion_destacados().asignar_etiquetas(
            platillo_id, cuerpo.get("etiquetas") if isinstance(cuerpo, dict) else None,
            sede_alcance=alcance_sede_actual(), actor_id=int(get_jwt_identity()),
        )
    except ErrorDestacados as error:
        return _error_destacados(error)
    return jsonify(resultado), 200


@bp.route("/api/admin/recomendado-del-dia", methods=["PUT"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/elegir_recomendado.yml"))
def elegir_recomendado_del_dia():
    """HU-14: el recomendado de HOY (hora de Lima) de la sede; si ya había uno, lo reemplaza."""
    cuerpo = request.get_json(silent=True)
    cuerpo = cuerpo if isinstance(cuerpo, dict) else {}
    sede_pedida = cuerpo.get("sede_id")
    try:
        resultado = crear_gestion_destacados().elegir_recomendado(
            cuerpo.get("producto_id"), sede_alcance=alcance_sede_actual(),
            sede_pedida=sede_pedida if isinstance(sede_pedida, int) and not isinstance(sede_pedida, bool) else None,
            actor_id=int(get_jwt_identity()),
        )
    except ErrorDestacados as error:
        return _error_destacados(error)
    return jsonify(resultado), 200


@bp.route("/api/admin/recomendado-del-dia", methods=["DELETE"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("carta/quitar_recomendado.yml"))
def quitar_recomendado_del_dia():
    try:
        resultado = crear_gestion_destacados().quitar_recomendado(
            sede_alcance=alcance_sede_actual(), sede_pedida=request.args.get("sede_id", type=int),
            actor_id=int(get_jwt_identity()),
        )
    except ErrorDestacados as error:
        return _error_destacados(error)
    return jsonify(resultado), 200


@bp.route("/api/recomendado-del-dia", methods=["GET"])
@swag_from(ruta_openapi("carta/recomendado.yml"))
def recomendado_del_dia():
    """Público y SIN caché: el recomendado de hoy de la sede (o `platillo: null`)."""
    sede_id = request.args.get("sede_id", type=int)
    if sede_id is None:
        return _error_destacados(ErrorDestacados("Indica la sede (sede_id).", 422, "SEDE_REQUERIDA"))
    return jsonify(crear_gestion_destacados().recomendado_de_hoy(sede_id)), 200


# --------------------------------------------------------------------------- favoritos y calificaciones (26b)
@bp.route("/api/favoritos/<int:producto_id>", methods=["PUT"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("carta/marcar_favorito.yml"))
def marcar_favorito(producto_id):
    """HU-15: idempotente (marcar dos veces no falla)."""
    try:
        return jsonify(crear_gestion_opiniones().marcar_favorito(int(get_jwt_identity()), producto_id)), 200
    except ErrorDestacados as error:
        return _error_destacados(error)


@bp.route("/api/favoritos/<int:producto_id>", methods=["DELETE"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("carta/quitar_favorito.yml"))
def quitar_favorito(producto_id):
    """HU-15: idempotente (quitar dos veces no falla)."""
    try:
        return jsonify(crear_gestion_opiniones().quitar_favorito(int(get_jwt_identity()), producto_id)), 200
    except ErrorDestacados as error:
        return _error_destacados(error)


@bp.route("/api/favoritos", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("carta/listar_favoritos.yml"))
def listar_favoritos():
    """Favoritos del cliente en la sede indicada (la lista se filtra por la sede activa)."""
    try:
        return jsonify(crear_gestion_opiniones().listar_favoritos(int(get_jwt_identity()), request.args.get("sede_id", type=int))), 200
    except ErrorDestacados as error:
        return _error_destacados(error)


@bp.route("/api/platillos/<int:platillo_id>/calificacion", methods=["PUT"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("carta/calificar_platillo.yml"))
def calificar_platillo(platillo_id):
    """HU-16, RN-14: crea o ACTUALIZA la calificación del cliente (una por producto)."""
    cuerpo = request.get_json(silent=True)
    try:
        resultado = crear_gestion_opiniones().calificar(
            int(get_jwt_identity()), platillo_id, cuerpo.get("estrellas") if isinstance(cuerpo, dict) else None
        )
    except ErrorDestacados as error:
        return _error_destacados(error)
    return jsonify(resultado), 200


@bp.route("/api/calificaciones/mias", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("carta/mis_calificaciones.yml"))
def mis_calificaciones():
    """Qué productos de la sede puede calificar el cliente y qué calificaciones ya dio (para la interfaz)."""
    try:
        return jsonify(crear_gestion_opiniones().mis_calificaciones(int(get_jwt_identity()), request.args.get("sede_id", type=int))), 200
    except ErrorDestacados as error:
        return _error_destacados(error)
