"""Application Factory — creación e inicialización de la app Flask."""
import re

from flask import Flask, jsonify
from flask_cors import CORS
from config import config
from app.core.infrastructure.base_alterna import aplicar_base_alterna
from app.core.infrastructure.config_obligatoria import ConfiguracionIncompleta, url_redis_produccion, validar_configuracion
from app.core.infrastructure.observabilidad import inicializar_sentry, registrar_telemetria_http
from app.core.infrastructure.sondas_salud import comprobar_dependencias, configurar_sondas
from app.core.presentation.salud import registrar_salud
from app.core.infrastructure.transporte_tls import contexto_tls, exigir_tls_mysql
from app.extensions import (
    RevocacionJwtNoDisponible,
    db,
    es_token_blocklist,
    init_redis,
    init_socketio,
    jwt,
    limiter,
    ma,
    migrate,
    origenes_cors,
)
from app.modules.pagos.infrastructure.gateway import (
    configurar_pasarela_pago,
    crear_pasarela_configurada,
)

from app.modules.menu.infrastructure.cloudinary_config import inicializar_cloudinary

class AplicacionFlask(Flask):
    def log_exception(self, exc_info):
        if self.config.get("ENTORNO") == "production":
            self.logger.error("Excepción no controlada (%s).", exc_info[0].__name__)
        else:
            super().log_exception(exc_info)


def create_app(config_name: str = "development") -> Flask:
    """Crea y configura la aplicación Flask según el entorno indicado."""
    app = AplicacionFlask(__name__)
    app.config.from_object(config[config_name])
    # Variables obligatorias por entorno (sin contraseñas ni claves por defecto en config.py).
    validar_configuracion(app.config)
    contexto_mysql = None
    if app.config["ENTORNO"] == "production":
        try:
            contexto_mysql = contexto_tls(app.config["MYSQL_SSL_CA"] or None)
        except (OSError, ValueError):
            raise ConfiguracionIncompleta("MYSQL_SSL_CA debe indicar un archivo de CA PEM legible y válido.") from None
        app.config["REDIS_URL"] = url_redis_produccion(app.config["REDIS_URL"])
        app.config["RATELIMIT_STORAGE_URI"] = app.config["REDIS_URL"]
        cola = app.config.get("SOCKETIO_MESSAGE_QUEUE")
        if cola:
            app.config["SOCKETIO_MESSAGE_QUEUE"] = url_redis_produccion(cola, "SOCKETIO_MESSAGE_QUEUE")
    # Sentry opcional: no hace nada sin SENTRY_DSN.
    inicializar_sentry(app.config)
    registrar_telemetria_http(app)
    # DB_NAME_OVERRIDE: base alterna (verificación/E2E) con lista cerrada; sin la variable no hace nada.
    aplicar_base_alterna(app.config)

    # Inicializar extensiones
    db.init_app(app)
    if contexto_mysql is not None:
        with app.app_context():
            exigir_tls_mysql(db.engine, contexto_mysql)
    jwt.init_app(app)
    ma.init_app(app)
    migrate.init_app(app, db)
    init_redis(app)
    with app.app_context():
        configurar_sondas(app, db.engine, contexto_mysql)
    inicializar_cloudinary(app)
    init_socketio(app)
    # Composition root: Menú recibe este puerto sin importar infraestructura de Reportes.
    from app.modules.reportes.bootstrap import crear_servicio_reportes

    app.extensions["consulta_mas_vendidos"] = crear_servicio_reportes()
    configurar_pasarela_pago(
        app,
        crear_pasarela_configurada(app.config["PAGO_GATEWAY_CLASS"]),
    )
    limiter.init_app(app)

    # Importar modelos para que Flask-Migrate detecte todas las tablas
    from app import models  # noqa: F401

    # Configurar CORS con orígenes del entorno
    origenes = origenes_cors(app)
    if app.config["ENTORNO"] == "production":
        # Flask-CORS interpreta caracteres como los corchetes de IPv6 como regex.
        origenes = [re.compile(r"\A" + re.escape(origen) + r"\Z", re.IGNORECASE) for origen in origenes]
    CORS(
        app,
        origins=origenes,
        # La descarga HU-50 necesita que Axios lea el nombre seguro enviado por el backend.
        expose_headers=["Content-Disposition", "X-Request-ID"],
    )

    # Callbacks JWT
    _registrar_callbacks_jwt(app)

    # Registrar blueprints
    from app.modules.autenticacion.presentation.routes import bp as auth_bp
    from app.modules.autenticacion.presentation.usuarios_routes import bp as usuarios_bp
    from app.modules.reservas.presentation.routes import mesas_bp
    from app.modules.reservas.presentation.routes import reservas_bp
    from app.modules.lista_espera.presentation.routes import bp as lista_espera_bp
    from app.modules.sedes.presentation.routes import bp as sede_bp
    from app.modules.sedes.presentation.admin_routes import bp as admin_parametros_bp
    from app.routes.carta_routes import bp as carta_bp
    from app.routes.takeaway_routes import bp as takeaway_bp, bp_pedidos
    from app.routes.webhook_routes import bp as webhooks_bp
    from app.modules.pagos.presentation.payment_routes import bp as pagos_bp
    from app.modules.inventario.presentation.routes import bp as inventario_bp
    from app.modules.cocina.presentation.routes import bp as cocina_bp
    from app.routes.admin_routes import bp as admin_bp
    from app.modules.fidelizacion.presentation.routes import bp as fidelizacion_bp
    from app.modules.fidelizacion.presentation.admin_routes import bp as fidelizacion_admin_bp
    from app.modules.atencion_mesa.presentation.routes import bp as atencion_mesa_bp
    from app.modules.pedidos.presentation.alertas_routes import bp as alertas_demora_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(usuarios_bp)
    app.register_blueprint(mesas_bp)
    app.register_blueprint(reservas_bp)
    app.register_blueprint(lista_espera_bp)
    app.register_blueprint(sede_bp)
    app.register_blueprint(admin_parametros_bp)
    app.register_blueprint(carta_bp)
    app.register_blueprint(takeaway_bp)
    app.register_blueprint(bp_pedidos)
    app.register_blueprint(pagos_bp)
    app.register_blueprint(inventario_bp)
    app.register_blueprint(webhooks_bp)
    app.register_blueprint(cocina_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(fidelizacion_bp)
    app.register_blueprint(fidelizacion_admin_bp)
    from app.modules.chatbot.presentation.routes import bp as chatbot_bp

    app.register_blueprint(chatbot_bp)

    # Fidelización reacciona a eventos de otros módulos sin depender de ellos.
    from app.modules.fidelizacion.presentation.eventos import registrar_eventos as registrar_fidelizacion

    registrar_fidelizacion()

    from app.modules.lista_espera.bootstrap import registrar_suscriptores as registrar_lista_espera

    registrar_lista_espera()

    # Comprobante digital de pago (HU-29): JSON/PDF y encolado del correo al confirmarse un pago.
    from app.modules.pagos.comprobante_bootstrap import registrar_suscriptores as registrar_comprobantes
    from app.modules.pagos.presentation.comprobante_routes import bp as comprobantes_bp

    app.register_blueprint(comprobantes_bp)
    registrar_comprobantes()

    # Reembolso de pagos (HU-30): POST /api/admin/pagos/{id}/reembolso.
    from app.modules.pagos.presentation.reembolso_routes import bp as reembolsos_bp

    app.register_blueprint(reembolsos_bp)

    # Pago tardío (V18): al detectarse, intenta el reembolso tras el commit (el job de reintento cubre los fallos).
    from app.modules.pagos.reembolso_bootstrap import registrar_suscriptores as registrar_pago_tardio

    registrar_pago_tardio()
    app.register_blueprint(atencion_mesa_bp)
    app.register_blueprint(alertas_demora_bp)

    # /api/dev — solo desarrollo/pruebas (ver app/routes/dev_routes.py):
    # nunca se registra en producción, sin importar el valor de DEBUG.
    if config_name != "production":
        from app.routes.dev_routes import bp as dev_bp

        app.register_blueprint(dev_bp)

    # Manejadores globales de errores JWT
    _registrar_manejadores_errores(app)

    # Documentación OpenAPI (/apidocs y /apispec.json); se apaga con SWAGGER_ENABLED=0.
    _configurar_swagger(app)

    registrar_salud(app, comprobar_dependencias)

    return app


def _configurar_swagger(app: Flask) -> None:
    """Publica Swagger UI (/apidocs/) y la especificación (/apispec.json), sin autenticación.

    Las definiciones viven en backend/docs/openapi/ (plantilla.yml + un YAML por endpoint, enlazado con @swag_from).
    Flasgger solo se importa aquí y en la capa de presentación; nunca en domain, application ni infrastructure.
    """
    if not app.config.get("SWAGGER_ENABLED", True):
        return
    import yaml
    from flasgger import Swagger

    from app.core.presentation.openapi import DIRECTORIO_OPENAPI

    with open(DIRECTORIO_OPENAPI / "plantilla.yml", encoding="utf-8") as archivo:
        plantilla = yaml.safe_load(archivo)
    Swagger(
        app,
        template=plantilla,
        config={
            "openapi": plantilla["openapi"],
            "headers": [],
            "specs": [
                {
                    "endpoint": "apispec",
                    "route": "/apispec.json",
                    "rule_filter": lambda regla: True,
                    "model_filter": lambda etiqueta: True,
                }
            ],
            "static_url_path": "/flasgger_static",
            "swagger_ui": True,
            "specs_route": "/apidocs/",
        },
    )


def _registrar_callbacks_jwt(app: Flask) -> None:
    """Registra callbacks de Flask-JWT-Extended."""

    @jwt.token_in_blocklist_loader
    def verificar_token_blocklist(_jwt_header, jwt_payload):
        return es_token_blocklist(
            jwt_payload["jti"], jwt_payload.get("sub"), jwt_payload.get("iat"),
            exigir_disponibilidad=jwt_payload.get("type") == "refresh",
        )

    @app.errorhandler(RevocacionJwtNoDisponible)
    def revocacion_no_disponible(_error):
        return jsonify({"error": "No se pudo verificar la sesión. Intente nuevamente."}), 503

    @jwt.expired_token_loader
    def token_expirado(_jwt_header, _jwt_payload):
        return jsonify({"error": "Token expirado. Inicie sesión nuevamente."}), 401

    @jwt.invalid_token_loader
    def token_invalido(_error):
        return jsonify({"error": "Token inválido."}), 401

    @jwt.unauthorized_loader
    def sin_autorizacion(_error):
        return jsonify({"error": "Se requiere autenticación."}), 401


def _registrar_manejadores_errores(app: Flask) -> None:
    """Registra manejadores de excepciones HTTP globales."""

    @app.errorhandler(400)
    def bad_request(error):
        return jsonify({"error": str(error.description) if error.description else "Solicitud inválida"}), 400

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": str(error.description) if error.description else "Recurso no encontrado"}), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        return jsonify({"error": "Método HTTP no permitido"}), 405

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return jsonify({"error": "Error interno del servidor"}), 500
