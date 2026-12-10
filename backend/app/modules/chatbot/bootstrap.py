"""Composición de puertos del asistente."""
import json
import logging
from time import monotonic

from flask import current_app, g

from app.extensions import ip_real_del_cliente as origen_chatbot

from .application.service import Conversar
from .infrastructure.catalogo import CatalogoDesdeServicios
from .infrastructure.contexto import SesionesChat
from .infrastructure.groq import GroqInterprete
from .infrastructure.proteccion import CircuitoGroq, cupo_local


def _limite(config, nombre, defecto, minimo, maximo):
    try:
        valor = int(config[nombre])
    except (TypeError, ValueError):
        return defecto
    return max(minimo, min(valor, maximo))


def _registrar_degradacion(error):
    logging.getLogger(__name__).warning("%s", json.dumps({
        "evento": "chatbot.redaccion_degradada", "request_id": g.get("request_id"),
        "categoria": error.categoria, "estado_http": error.estado_http,
    }))


def crear_chatbot(origen: str):
    config = current_app.config
    sesiones = SesionesChat(
        current_app.extensions["redis"],
        _limite(config, "CHATBOT_TTL_S", 900, 60, 1800),
        _limite(config, "CHATBOT_RPM_ORIGEN", 5, 1, 12),
        _limite(config, "CHATBOT_RPM_GLOBAL", 12, 1, 25),
        _limite(config, "CHATBOT_RPD_GLOBAL", 300, 1, 900),
    )
    plazo = _limite(config, "CHATBOT_TIMEOUT_S", 7, 1, 15)
    proveedor = current_app.extensions.get("chatbot_interprete")
    if proveedor is None:
        proveedor = GroqInterprete(
            config["GROQ_API_KEY"], config["GROQ_MODEL"],
            plazo,
            _limite(config, "CHATBOT_MAX_TOKENS", 256, 96, 768),
            admitir=lambda: sesiones.admitir_proveedor(origen), fin=monotonic() + plazo,
            circuito=current_app.extensions.setdefault("chatbot_circuito_groq", CircuitoGroq()),
            registrar_degradacion=_registrar_degradacion,
        )
    catalogo = current_app.extensions.get("chatbot_catalogo")
    return Conversar(catalogo if catalogo is not None else CatalogoDesdeServicios(), proveedor), sesiones
