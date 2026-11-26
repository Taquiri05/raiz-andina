"""Rutas de lectura del panel administrativo — /api/admin (contratos sin cambios)."""
import base64
from datetime import date

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_jwt_identity

from app.core.auditoria import crear_servicio_auditoria
from app.core.domain.auditoria import ErrorConsultaAuditoria
from app.core.domain.paginacion import paginacion_solicitada
from app.modules.pedidos.bootstrap import crear_servicio_pedidos
from app.modules.reportes.bootstrap import (
    crear_servicio_exportaciones_asincronas,
    crear_servicio_reportes,
)
from app.modules.reportes.application.exportaciones_async import (
    ErrorColaNoDisponible,
    ErrorReporteNoListo,
    ErrorSolicitudNoEncontrada,
    MAX_DIAS_EXPORTACION_INMEDIATA,
)
from app.modules.reportes.application.service import ErrorFormatoExportacion
from app.modules.reportes.domain.ventas import ErrorRangoVentas, rango_ventas
from app.core.domain.tiempo import ahora_columna
from app.modules.reservas.bootstrap import crear_servicio_reservas
from app.utils.decorators import alcance_sede_actual, rol_requerido
from app.utils.exceptions import ServiceError
from flasgger import swag_from
from app.core.presentation.openapi import ruta_openapi

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _manejar_error(error: ServiceError):
    cuerpo = {"error": error.message}
    if error.codigo:
        cuerpo["codigo"] = error.codigo
    return jsonify(cuerpo), error.status_code


def _sin_cache(respuesta):
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


def _sede_reportes_solicitada(datos=None) -> int | None:
    """Impone el alcance JWT y no revela sedes ajenas a ADMIN_SEDE."""
    alcance = alcance_sede_actual()
    valor = (datos or request.args).get("sede_id")
    if valor is None or valor == "":
        return alcance
    try:
        solicitada = int(valor)
    except ValueError as error:
        raise ServiceError("sede_id debe ser un número entero.", 422, codigo="SEDE_INVALIDA") from error
    if alcance is not None and solicitada != alcance:
        raise ServiceError("Recurso no encontrado.", 404, codigo="RECURSO_NO_ENCONTRADO")
    return solicitada if alcance is None else alcance


def _fecha(valor: str | None) -> date | None:
    """Fecha AAAA-MM-DD de la query; un valor inválido es un 422 claro, nunca un 500."""
    if not valor:
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError as error:
        raise ServiceError("La fecha debe tener el formato AAAA-MM-DD.", 422, codigo="FECHA_INVALIDA") from error


def _datos_exportacion() -> dict:
    """Acepta el mismo contrato en query (27b) o JSON (27c)."""
    cuerpo = request.get_json(silent=True)
    return {**request.args.to_dict(), **(cuerpo if isinstance(cuerpo, dict) else {})}


def _rango_exportacion(datos: dict):
    return rango_ventas(datos.get("desde"), datos.get("hasta"), ahora_columna().date())


def _tipo_contenido(formato: str) -> str:
    return (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if formato == "xlsx"
        else "application/pdf"
    )


@bp.route("/auditoria", methods=["GET"])
@rol_requerido("SUPER_ADMIN")
@swag_from(ruta_openapi("admin/auditoria.yml"))
def listar_auditoria():
    """GET /api/admin/auditoria — consulta inmutable (RF-ADM-05, HU-51)."""
    try:
        return jsonify(crear_servicio_auditoria().listar(request.args)), 200
    except ErrorConsultaAuditoria as error:
        return jsonify({"error": error.mensaje}), error.status_code


@bp.route("/dashboard", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/dashboard.yml"))
def dashboard():
    """GET /api/admin/dashboard — Métricas del día (RF-21)."""
    sede_id = alcance_sede_actual()
    if sede_id is None and request.args.get("sede_id"):
        # Solo el SUPER_ADMIN (sin sede propia) puede acotar el dashboard a una sede.
        try:
            sede_id = int(request.args["sede_id"])
        except ValueError:
            return jsonify({"error": "sede_id debe ser un número entero."}), 400
    return _sin_cache(jsonify(crear_servicio_reportes().dashboard_del_dia(sede_id=sede_id))), 200


@bp.route("/reportes/ventas", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/reporte_ventas.yml"))
def dashboard_ventas():
    """HU-49: una respuesta consistente para tarjetas, series y comparativo."""
    try:
        sede_id = _sede_reportes_solicitada()
        incluir_sedes = alcance_sede_actual() is None
        datos = crear_servicio_reportes().obtener_dashboard_ventas(
            desde=request.args.get("desde"),
            hasta=request.args.get("hasta"),
            sede_id=sede_id,
            incluir_sedes=incluir_sedes,
            orden_productos=request.args.get("orden", "monto"),
        )
    except ErrorRangoVentas as error:
        return _sin_cache(jsonify({"error": error.mensaje, "codigo": error.codigo})), 422
    except ServiceError as error:
        respuesta, estado = _manejar_error(error)
        return _sin_cache(respuesta), estado
    return _sin_cache(jsonify(datos)), 200


@bp.route("/reportes/ventas/exportar", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/exportar_ventas.yml"))
def exportar_ventas():
    """HU-50: descarga una representación de la misma fuente D1 del reporte."""
    try:
        datos_solicitud = _datos_exportacion()
        rango = _rango_exportacion(datos_solicitud)
        if (rango.hasta - rango.desde).days + 1 > MAX_DIAS_EXPORTACION_INMEDIATA:
            return _sin_cache(jsonify({
                "error": "Los rangos mayores de 31 días se generan en segundo plano.",
                "codigo": "RANGO_REQUIERE_COLA",
            })), 422
        sede_id = _sede_reportes_solicitada(datos_solicitud)
        formato = datos_solicitud.get("formato", "").lower()
        contenido = crear_servicio_reportes().exportar_ventas(
            desde=datos_solicitud.get("desde"),
            hasta=datos_solicitud.get("hasta"),
            sede_id=sede_id,
            incluir_sedes=alcance_sede_actual() is None,
            formato=formato,
        )
    except (ErrorRangoVentas, ErrorFormatoExportacion) as error:
        return _sin_cache(jsonify({"error": error.mensaje, "codigo": error.codigo})), 422
    except ServiceError as error:
        respuesta, estado = _manejar_error(error)
        return _sin_cache(respuesta), estado

    nombre = f"reporte-ventas-{datos_solicitud.get('desde', 'periodo')}-{datos_solicitud.get('hasta', 'periodo')}.{formato}"
    tipo = _tipo_contenido(formato)
    crear_servicio_auditoria().registrar(
        usuario_id=int(get_jwt_identity()),
        sede_id=sede_id,
        accion="EXPORTAR",
        entidad="reportes",
        datos_despues={
            "sede_id": sede_id,
            "fecha_desde": datos_solicitud.get("desde"),
            "fecha_hasta": datos_solicitud.get("hasta"),
            "formato": formato.upper(),
            "modo": "CONSOLIDADO" if sede_id is None else "SEDE",
        },
    )
    respuesta = Response(contenido, mimetype=tipo)
    respuesta.headers["Content-Disposition"] = f'attachment; filename="{nombre}"'
    return _sin_cache(respuesta), 200


@bp.route("/reportes/ventas/exportar/solicitudes", methods=["POST"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/solicitar_exportacion.yml"))
def solicitar_exportacion_ventas():
    """27c: encola exclusivamente rangos de más de 31 días."""
    try:
        datos = _datos_exportacion()
        rango = _rango_exportacion(datos)
        if (rango.hasta - rango.desde).days + 1 <= MAX_DIAS_EXPORTACION_INMEDIATA:
            return _sin_cache(jsonify({
                "error": "Use la descarga inmediata para rangos de hasta 31 días.",
                "codigo": "RANGO_NO_REQUIERE_COLA",
            })), 422
        formato = str(datos.get("formato", "")).lower()
        if formato not in {"xlsx", "pdf"}:
            raise ErrorFormatoExportacion()
        sede_id = _sede_reportes_solicitada(datos)
        resultado = crear_servicio_exportaciones_asincronas().solicitar(
            usuario_id=int(get_jwt_identity()),
            sede_id=sede_id,
            desde=rango.desde.isoformat(),
            hasta=rango.hasta.isoformat(),
            formato=formato,
            incluir_sedes=alcance_sede_actual() is None,
        )
    except (ErrorRangoVentas, ErrorFormatoExportacion) as error:
        return _sin_cache(jsonify({"error": error.mensaje, "codigo": error.codigo})), 422
    except ErrorColaNoDisponible as error:
        return _sin_cache(jsonify({"error": error.mensaje, "codigo": error.codigo})), 503
    except ServiceError as error:
        respuesta, estado = _manejar_error(error)
        return _sin_cache(respuesta), estado
    return _sin_cache(jsonify(resultado)), 202


@bp.route("/reportes/ventas/exportar/solicitudes/<solicitud_id>", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/estado_exportacion.yml"))
def estado_exportacion_ventas(solicitud_id: str):
    try:
        resultado = crear_servicio_exportaciones_asincronas().estado(
            solicitud_id, int(get_jwt_identity())
        )
    except ErrorSolicitudNoEncontrada as error:
        return _sin_cache(jsonify({"error": error.mensaje, "codigo": error.codigo})), 404
    return _sin_cache(jsonify(resultado)), 200


@bp.route("/reportes/ventas/exportar/solicitudes/<solicitud_id>/descargar", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/descargar_exportacion.yml"))
def descargar_exportacion_ventas(solicitud_id: str):
    try:
        solicitud = crear_servicio_exportaciones_asincronas().descarga(
            solicitud_id, int(get_jwt_identity())
        )
    except ErrorSolicitudNoEncontrada as error:
        return _sin_cache(jsonify({"error": error.mensaje, "codigo": error.codigo})), 404
    except ErrorReporteNoListo as error:
        return _sin_cache(jsonify({"error": error.mensaje, "codigo": error.codigo})), 409

    nombre = f"reporte-ventas-{solicitud['desde']}-{solicitud['hasta']}.{solicitud['formato']}"
    respuesta = Response(
        base64.b64decode(solicitud["contenido"]), mimetype=_tipo_contenido(solicitud["formato"])
    )
    respuesta.headers["Content-Disposition"] = f'attachment; filename="{nombre}"'
    return _sin_cache(respuesta), 200


@bp.route("/reservas/historial", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/historial_reservas.yml"))
def historial_reservas():
    """GET /api/admin/reservas/historial — Historial de reservas de la sede (RF-23)."""
    try:
        fecha = _fecha(request.args.get("fecha"))
    except ServiceError as error:
        return _manejar_error(error)
    reservas = crear_servicio_reservas().listar_reservas(
        fecha=fecha,
        estado=request.args.get("estado"),
        sede_id=alcance_sede_actual(),
    )
    return jsonify(reservas), 200


@bp.route("/takeaway/historial", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/historial_pedidos.yml"))
def historial_pedidos():
    """GET /api/admin/takeaway/historial — Historial de pedidos (RF-24)."""
    try:
        fecha = _fecha(request.args.get("fecha"))
    except ServiceError as error:
        return _manejar_error(error)
    pedidos = crear_servicio_pedidos().listar_pedidos(
        fecha=fecha,
        estado=request.args.get("estado"),
        sede_id=alcance_sede_actual(),
    )
    return jsonify(pedidos), 200


@bp.route("/pedidos", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/pedidos.yml"))
def listar_pedidos_admin():
    """
    GET /api/admin/pedidos — Pedidos de la sede, filtrables por estado,
    estado_pago y rango de fecha (RF-PED-07, HU-21 CA1/CA3).

    `sede_id` en la query solo tiene efecto para SUPER_ADMIN: un ADMIN_SEDE
    siempre queda forzado a la suya por `alcance_sede_actual()` (ESC-09).

    Sin `page` ni `page_size` responde la lista completa (contrato histórico);
    con alguno, `{items, total, page, page_size, pages}` (defecto 20, máximo 100).
    """
    alcance = alcance_sede_actual()
    sede_id = alcance if alcance is not None else request.args.get("sede_id", type=int)
    try:
        fecha_desde = _fecha(request.args.get("fecha_desde"))
        fecha_hasta = _fecha(request.args.get("fecha_hasta"))
    except ServiceError as error:
        return _manejar_error(error)
    pedidos = crear_servicio_pedidos().listar_pedidos_admin(
        estado=request.args.get("estado"),
        estado_pago=request.args.get("estado_pago"),
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        sede_id=sede_id,
        paginacion=paginacion_solicitada(
            request.args.get("page", type=int), request.args.get("page_size", type=int)
        ),
    )
    return jsonify(pedidos), 200


@bp.route("/pedidos/<int:pedido_id>", methods=["GET"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE")
@swag_from(ruta_openapi("admin/pedido_detalle.yml"))
def obtener_pedido_admin(pedido_id):
    """GET /api/admin/pedidos/:id — Detalle completo (RF-PED-07, HU-21 CA2)."""
    try:
        pedido = crear_servicio_pedidos().obtener_pedido_admin(pedido_id, sede_id=alcance_sede_actual())
        return jsonify(pedido), 200
    except ServiceError as error:
        return _manejar_error(error)
