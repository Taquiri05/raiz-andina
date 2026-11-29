"""Registros HTTP sin datos de la petición y telemetría opcional en Sentry."""

import json
import logging
import os
from collections.abc import Mapping
from time import perf_counter
from uuid import uuid4

from flask import g, has_request_context, request

logger = logging.getLogger(__name__)
log_http = logging.getLogger(f"{__name__}.http")


def registrar_telemetria_http(app):
    @app.before_request
    def iniciar_medicion():
        g.request_id = uuid4().hex
        g.request_inicio = perf_counter()

    @app.after_request
    def emitir_medicion(respuesta):
        if g.get("request_id") is None:
            return respuesta
        respuesta.headers["X-Request-ID"] = g.request_id
        if app.config["ENTORNO"] == "production":
            log_http.info(json.dumps({
                "event": "http.request",
                "request_id": g.request_id,
                "method": request.method if request.method in (
                    "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS",
                ) else "OTHER",
                "route": request.url_rule.rule if request.url_rule else None,
                "status": respuesta.status_code,
                "duration_ms": round((perf_counter() - g.request_inicio) * 1000, 2),
            }))
        return respuesta

    if app.config["ENTORNO"] == "production" and not log_http.handlers:
        log_http.addHandler(logging.StreamHandler())
        log_http.setLevel(logging.INFO)
        log_http.propagate = False


def _filtrar_evento(evento, _hint):
    """Conservar solo campos generados por el SDK y diagnósticos sin valores."""
    limpio = {campo: evento[campo] for campo in (
        "event_id", "timestamp", "platform", "level", "environment", "release", "type", "start_timestamp",
    ) if campo in evento}
    if has_request_context() and (request_id := g.get("request_id")):
        limpio["tags"] = {"request_id": request_id}
    if "exception" in evento:
        limpio["exception"] = {"values": [
            {campo: valor[campo] for campo in ("type", "module") if campo in valor}
            for valor in evento["exception"].get("values", [])
        ]}
    elif evento.get("type") != "transaction":
        # Los mensajes libres de terceros podrían contener datos sensibles.
        return None
    if evento.get("type") == "transaction":
        limpio["transaction"] = (
            request.url_rule.rule if has_request_context() and request.url_rule else "transaccion"
        )
        traza = evento.get("contexts", {}).get("trace", {})
        limpio["contexts"] = {"trace": {campo: traza[campo] for campo in (
            "trace_id", "span_id", "parent_span_id", "op", "status",
        ) if campo in traza}}
        limpio["spans"] = []
    return limpio


def inicializar_sentry(config: Mapping) -> bool:
    """Activa Sentry únicamente si se ha configurado un DSN."""
    dsn = str(config.get("SENTRY_DSN") or "").strip()
    if not dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        logger.warning("SENTRY_DSN está definido pero sentry-sdk no está instalado: Sentry queda desactivado.")
        return False
    sentry_sdk.init(
        dsn=dsn,
        environment=config.get("ENTORNO"),
        release=os.getenv("SENTRY_RELEASE") or None,
        traces_sample_rate=float(config.get("SENTRY_TRACES_SAMPLE_RATE") or 0),
        send_default_pii=False,
        include_local_variables=False,
        max_request_body_size="never",
        before_send=_filtrar_evento,
        before_send_transaction=_filtrar_evento,
    )
    return True
