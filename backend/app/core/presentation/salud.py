"""Rutas de salud consumidas por E2E, Compose y las sondas del contenedor."""

from flask import jsonify
from flasgger import swag_from

from app.core.presentation.openapi import ruta_openapi


def registrar_salud(app, comprobar_dependencias):
    @app.get("/api/health")
    @swag_from(ruta_openapi("sistema/health.yml"))
    def health():
        cuerpo = {"status": "ok", "message": "API Raíz Andina"}
        base_alterna = app.config.get("BASE_ALTERNA_ACTIVA")
        if base_alterna and app.config.get("ENTORNO") == "development":
            cuerpo["database"] = base_alterna
        return jsonify(cuerpo)

    @app.get("/api/health/live")
    @swag_from(ruta_openapi("sistema/liveness.yml"))
    def liveness():
        return jsonify(status="ok")

    @app.get("/api/health/ready")
    @swag_from(ruta_openapi("sistema/readiness.yml"))
    def readiness():
        estados = comprobar_dependencias(app)
        if all(estado == "ok" for estado in estados.values()):
            return jsonify(status="ok", dependencies=estados)
        return jsonify(
            status="unavailable",
            dependencies=estados,
            error="El servicio no está disponible.",
            codigo="DEPENDENCIAS_NO_DISPONIBLES",
        ), 503
