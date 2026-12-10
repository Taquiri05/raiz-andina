import json
import logging

from flask import Blueprint, current_app, g, jsonify, request
from flasgger import swag_from
from marshmallow import ValidationError
from werkzeug.exceptions import RequestEntityTooLarge

from app.core.presentation.openapi import ruta_openapi
from ..application.ports import (
    CuotaAgotada, FuentePublicaNoDisponible, LimiteProveedor, ProveedorNoDisponible, SesionNoDisponible,
)
from ..bootstrap import crear_chatbot, cupo_local, origen_chatbot
from .schemas import ConversacionSchema

bp = Blueprint("chatbot", __name__, url_prefix="/api/chatbot")
logger = logging.getLogger(__name__)


def _registrar_503(error):
    evento = {
        "evento": "chatbot.fallo_503",
        "request_id": g.get("request_id"),
        "categoria": error.categoria,
    }
    if isinstance(error, ProveedorNoDisponible):
        evento.update(
            componente="groq", estado_http=error.estado_http,
            codigo_proveedor=error.codigo_proveedor, motivo_finalizacion=error.motivo_finalizacion,
        )
    elif isinstance(error, FuentePublicaNoDisponible):
        evento.update(componente="servicio_publico", operacion=error.operacion)
    else:
        evento.update(componente="redis", operacion=error.operacion)
    logger.warning("%s", json.dumps(evento))


def _disponible():
    return current_app.config["CHATBOT_ENABLED"] and bool(
        current_app.config["GROQ_API_KEY"] or current_app.extensions.get("chatbot_interprete")
    )


@bp.get("/estado")
@swag_from(ruta_openapi("chatbot/estado.yml"))
def estado():
    return jsonify(habilitado=_disponible())


@bp.post("/conversacion")
@swag_from(ruta_openapi("chatbot/conversacion.yml"))
def conversar():
    if not _disponible():
        return jsonify(error="El asistente no está habilitado.", codigo="CHATBOT_DESACTIVADO"), 404
    if request.content_length and request.content_length > 4096:
        return jsonify(error="El mensaje supera el tamaño permitido.", codigo="CHATBOT_ENTRADA_INVALIDA"), 413
    request.max_content_length = 4096
    try:
        datos = ConversacionSchema().load(request.get_json(silent=True))
    except RequestEntityTooLarge:
        return jsonify(error="El mensaje supera el tamaño permitido.", codigo="CHATBOT_ENTRADA_INVALIDA"), 413
    except ValidationError:
        return jsonify(error="Envía un mensaje de hasta 480 caracteres.", codigo="CHATBOT_ENTRADA_INVALIDA"), 400
    origen = origen_chatbot()
    try:
        with cupo_local():
            servicio, sesiones = crear_chatbot(origen)
            conversacion, _ = sesiones.cargar(datos["conversacion"], origen)
            with sesiones.turno(conversacion) as turno:
                _, previo = sesiones.cargar(conversacion, origen)
                sesiones.admitir(origen, datos["mensaje"], conversacion)
                resultado, contexto = servicio.ejecutar(datos["mensaje"], datos["sede_id"], previo)
                sesiones.guardar(conversacion, origen, contexto, turno)
    except (CuotaAgotada, LimiteProveedor):
        return jsonify(error="El asistente está recibiendo muchas consultas. Inténtalo en un momento.", codigo="CHATBOT_LIMITE"), 429
    except (ProveedorNoDisponible, SesionNoDisponible, FuentePublicaNoDisponible) as error:
        _registrar_503(error)
        return jsonify(error="El asistente no está disponible en este momento. Puedes seguir usando la carta y las reservas.", codigo="CHATBOT_NO_DISPONIBLE"), 503
    return jsonify(conversacion=conversacion, **resultado)
