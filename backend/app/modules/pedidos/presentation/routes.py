"""Rutas de pedidos — /api/takeaway (flujo heredado) y /api/pedidos (RF-PED-01 a 07)."""
from datetime import date
from uuid import UUID

from flask import Blueprint, current_app, jsonify, request
from flasgger import swag_from
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required
from marshmallow import EXCLUDE, ValidationError

from app.core.presentation.openapi import ruta_openapi
from app.schemas.invitado_schema import InvitadoSchema
from app.schemas.takeaway_schema import (
    PedidoCreateSchema,
    TakeawayCreateSchema,
    TakeawayEstadoSchema,
)
from app.modules.pedidos.application.cancelar_cliente import CredencialesCliente
from app.modules.pedidos.bootstrap import crear_cancelar_pedido_cliente, crear_repetir_pedido, crear_servicio_pedidos
from app.modules.pagos.workflow_bootstrap import crear_servicio_pagos
from app.modules.pedidos.domain.errores import ErrorPedidos
from app.modules.pedidos.domain.sede import SEDE_TAKEAWAY

takeaway_service = crear_servicio_pedidos()
repetir_pedido = crear_repetir_pedido()
from app.utils.decorators import alcance_sede_actual, rol_requerido, staff_requerido
from app.utils.exceptions import ServiceError

bp = Blueprint("takeaway", __name__, url_prefix="/api/takeaway")
bp_pedidos = Blueprint("pedidos", __name__, url_prefix="/api/pedidos")


def _manejar_error(error: ServiceError):
    respuesta = {"error": error.message}
    if error.campo:
        respuesta["campo"] = error.campo
    if error.detalles:
        respuesta["detalles"] = error.detalles
    if getattr(error, "codigo", None):
        respuesta["codigo"] = error.codigo
    return jsonify(respuesta), error.status_code


def _responder_error_pedidos(error: ErrorPedidos):
    """Errores de dominio de Pedidos: `{"error": mensaje}` y, si existe, `codigo` estable."""
    cuerpo = {"error": error.mensaje}
    if error.codigo:
        cuerpo["codigo"] = error.codigo
    return jsonify(cuerpo), error.status_code


def _credenciales_seguimiento():
    """Extrae alcance JWT o el token opaco enviado por un invitado."""
    identity = get_jwt_identity()
    claims = get_jwt() if identity else {}
    return {
        "usuario_id": int(identity) if identity else None,
        "rol": claims.get("rol"),
        "sede_id": claims.get("sede_id"),
        "token_seguimiento": request.headers.get("X-Seguimiento-Token"),
    }


def _intento_checkout():
    intento = request.headers.get("Idempotency-Key")
    if intento is not None:
        try:
            clave = UUID(intento)
            if clave.version != 4 or str(clave) != intento:
                raise ValueError()
        except ValueError:
            raise ServiceError("Clave de checkout inválida.", 400, codigo="CHECKOUT_CLAVE_INVALIDA") from None
    return intento


@bp.route("", methods=["POST"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("takeaway/crear.yml"))
def crear():
    """POST /api/takeaway — Crear pedido takeaway."""
    schema = TakeawayCreateSchema()
    try:
        datos = schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Datos inválidos", "detalles": err.messages}), 400

    try:
        identidad = get_jwt_identity()
        claims = get_jwt() if identidad else {}
        if claims.get("rol") in ("MOZO", "COCINA", "ADMIN_SEDE") and claims.get("sede_id") != SEDE_TAKEAWAY:
            raise ErrorPedidos("No tiene acceso a los pedidos de esta sede.", 403, "SEDE_NO_AUTORIZADA")
        pedido = takeaway_service.crear_pedido_takeaway(
            datos, usuario_id=int(identidad) if identidad else None, intento=_intento_checkout(),
        )
        return jsonify(pedido), 201, {"Cache-Control": "no-store"}
    except ErrorPedidos as e:
        return _responder_error_pedidos(e)
    except ServiceError as e:
        return _manejar_error(e)


@bp.route("/estado/<codigo>", methods=["GET"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("takeaway/consultar_estado.yml"))
def consultar_estado(codigo):
    """GET /api/takeaway/estado/:codigo — Consultar estado por código."""
    try:
        pedido = takeaway_service.consultar_estado_por_codigo(codigo, **_credenciales_seguimiento())
        return jsonify(pedido), 200
    except ServiceError as e:
        return _manejar_error(e)


@bp.route("", methods=["GET"])
@staff_requerido
@swag_from(ruta_openapi("takeaway/listar.yml"))
def listar():
    """GET /api/takeaway — Listar pedidos con filtros."""
    fecha_str = request.args.get("fecha")
    estado = request.args.get("estado")
    try:
        fecha = date.fromisoformat(fecha_str) if fecha_str else None
    except ValueError:
        return jsonify({"error": "La fecha debe tener el formato AAAA-MM-DD.", "codigo": "FECHA_INVALIDA"}), 422

    pedidos = takeaway_service.listar_pedidos(
        fecha=fecha, estado=estado, sede_id=alcance_sede_actual()
    )
    return jsonify(pedidos), 200


@bp.route("/<int:pedido_id>", methods=["GET"])
@staff_requerido
@swag_from(ruta_openapi("takeaway/obtener.yml"))
def obtener(pedido_id):
    """GET /api/takeaway/:id — Detalle de pedido."""
    try:
        pedido = takeaway_service.obtener_pedido(pedido_id, sede_id=alcance_sede_actual())
        return jsonify(pedido), 200
    except ServiceError as e:
        return _manejar_error(e)


@bp.route("/<int:pedido_id>/estado", methods=["PATCH"])
@staff_requerido
@swag_from(ruta_openapi("takeaway/estado.yml"))
def actualizar_estado(pedido_id):
    """PATCH /api/takeaway/:id/estado — Actualizar estado del pedido."""
    schema = TakeawayEstadoSchema()
    try:
        datos = schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Datos inválidos", "detalles": err.messages}), 400

    try:
        resultado = takeaway_service.actualizar_estado_pedido(
            pedido_id, datos["estado"], sede_id=alcance_sede_actual(),
            actor_id=int(get_jwt_identity()),
        )
        return jsonify(resultado), 200
    except ServiceError as e:
        return _manejar_error(e)


# =============================================================================
# Módulo Pedidos completo (Paso 5) — /api/pedidos, RF-PED-01 a 07.
# =============================================================================


@bp_pedidos.route("", methods=["POST"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("pedidos/crear.yml"))
def crear_pedido():
    """
    POST /api/pedidos — Crear pedido de delivery/recojo (RF-PED-01 a 03, 06).

    Acepta cliente autenticado (JWT opcional) o invitado (RF-AUT-06): sin
    JWT, se exigen además los datos de invitado (`InvitadoSchema`).
    """
    body = request.get_json() or {}

    schema = PedidoCreateSchema()
    try:
        datos = schema.load(body)
    except ValidationError as err:
        return jsonify({"error": "Datos inválidos", "detalles": err.messages}), 400

    identity = get_jwt_identity()
    usuario_id = int(identity) if identity else None

    if usuario_id is None:
        try:
            datos.update(InvitadoSchema().load(body, unknown=EXCLUDE))
        except ValidationError as err:
            return jsonify({"error": "Datos de invitado inválidos", "detalles": err.messages}), 400

    try:
        pedido = takeaway_service.crear_pedido(datos, usuario_id=usuario_id, intento=_intento_checkout())
        return jsonify(pedido), 201, {"Cache-Control": "no-store"}
    except ErrorPedidos as e:
        return _responder_error_pedidos(e)
    except ServiceError as e:
        return _manejar_error(e)


@bp_pedidos.route("/mis-pedidos", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("pedidos/historial.yml"))
def listar_mis_pedidos():
    """
    GET /api/pedidos/mis-pedidos - Historial paginado del cliente autenticado.

    El usuario objetivo nunca llega por parámetros de la solicitud: se toma
    exclusivamente de la identidad JWT para evitar acceder a pedidos ajenos.
    """
    pagina = request.args.get("pagina", request.args.get("page", 1), type=int)
    por_pagina = request.args.get(
        "por_pagina", request.args.get("per_page", 10), type=int
    )
    if pagina is None or por_pagina is None or pagina < 1 or not 1 <= por_pagina <= 50:
        return jsonify(
            {
                "error": (
                    "Los parámetros de paginación son inválidos. "
                    "pagina debe ser mayor que cero y por_pagina debe estar entre 1 y 50."
                )
            }
        ), 400

    return jsonify(
        takeaway_service.listar_pedidos_cliente(
            int(get_jwt_identity()), pagina=pagina, por_pagina=por_pagina
        )
    ), 200


@bp_pedidos.route("/<int:pedido_id>/repetir", methods=["GET"])
@rol_requerido("CLIENTE")
@swag_from(ruta_openapi("pedidos/repetir.yml"))
def repetir(pedido_id):
    """
    GET /api/pedidos/:id/repetir - Líneas para repetir un pedido propio (HU-23, RF-PED-09).

    Solo lectura: no crea pedidos ni toca el carrito. El cliente sale de la identidad JWT.
    """
    try:
        resultado = repetir_pedido.ejecutar(pedido_id, int(get_jwt_identity()))
    except ErrorPedidos as error:
        return _responder_error_pedidos(error)
    return jsonify(_serializar_repeticion(resultado)), 200


def _serializar_repeticion(resultado: dict) -> dict:
    """Dinero con el mismo formato que el resto de la API (números con dos decimales)."""
    return {
        **resultado,
        "items_agregables": [
            {
                **item,
                "precio_original": float(item["precio_original"]),
                "precio_actual": float(item["precio_actual"]),
            }
            for item in resultado["items_agregables"]
        ],
    }


@bp_pedidos.route("/estado/<codigo>", methods=["GET"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("pedidos/consultar.yml"))
def consultar_pedido_por_codigo(codigo):
    """GET /api/pedidos/estado/:codigo — Seguimiento en tiempo real (RF-PED-05)."""
    try:
        credenciales = _credenciales_seguimiento()
        pedido = takeaway_service.consultar_pedido_por_codigo(codigo, **credenciales)
        if _conciliar_pago_pendiente(codigo, pedido):
            pedido = takeaway_service.consultar_pedido_por_codigo(codigo, **credenciales)
        return jsonify(pedido), 200
    except ServiceError as e:
        return _manejar_error(e)


def _conciliar_pago_pendiente(codigo: str, pedido: dict) -> bool:
    """Respaldo del webhook: con el pago pendiente consulta a la pasarela (máx. 1 vez cada 5 s por pedido).

    Devuelve True si el pago cambió de estado. Un fallo del proveedor nunca llega al cliente.
    """
    ultimo_pago = pedido.get("ultimo_pago") or {}
    if pedido.get("estado_pago") != "PENDIENTE" or ultimo_pago.get("estado") != "PENDIENTE":
        return False
    try:
        return bool(crear_servicio_pagos().conciliar_pedido_bajo_demanda(codigo)["cambio"])
    except Exception as error:  # noqa: BLE001 - el seguimiento debe responder aunque la conciliación falle
        current_app.logger.error("Conciliación bajo demanda fallida (%s).", type(error).__name__)
        return False


@bp_pedidos.route("/<int:pedido_id>/cancelar-cliente", methods=["POST"])
@jwt_required(optional=True)
@swag_from(ruta_openapi("pedidos/cancelar_cliente.yml"))
def cancelar_pedido_cliente(pedido_id):
    """POST /api/pedidos/:id/cancelar-cliente — HU-24: el cliente (o el invitado con su token) cancela un pedido
    RECIBIDO; si ya pagó en línea, el reembolso es automático y sincrónico. No toca la ruta del Mozo."""
    identidad = get_jwt_identity()
    claims = get_jwt() if identidad else {}
    credenciales = CredencialesCliente(
        usuario_id=int(identidad) if identidad else None,
        rol=claims.get("rol"),
        token_seguimiento=request.headers.get("X-Seguimiento-Token"),
    )
    try:
        return jsonify(crear_cancelar_pedido_cliente().ejecutar(pedido_id, credenciales)), 200
    except ErrorPedidos as error:
        return _responder_error_pedidos(error)


@bp_pedidos.route("/<int:pedido_id>/estado", methods=["PATCH"])
@rol_requerido("SUPER_ADMIN", "ADMIN_SEDE", "COCINA", "MOZO")
@swag_from(ruta_openapi("pedidos/cambiar_estado.yml"))
def cambiar_estado_pedido(pedido_id):
    """PATCH /api/pedidos/:id/estado — Avanza o cancela el pedido (RF-PED-04)."""
    schema = TakeawayEstadoSchema()
    try:
        datos = schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"error": "Datos inválidos", "detalles": err.messages}), 400

    try:
        resultado = takeaway_service.cambiar_estado_pedido(
            pedido_id,
            datos["estado"],
            sede_id=alcance_sede_actual(),
            usuario_id=int(get_jwt_identity()),
            rol=get_jwt().get("rol"),
        )
        return jsonify(resultado), 200
    except ServiceError as e:
        return _manejar_error(e)


