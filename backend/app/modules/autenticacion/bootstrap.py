"""Composition root del módulo Autenticación."""
from flask import current_app

from app.extensions import db, limiter
from app.services.auditoria_service import registrar_auditoria

from .application.service import ServicioAutenticacion
from .infrastructure.jwt import EmisorJWTFlask, RevocadorJWTRedis
from .infrastructure.mailer import CorreoDesarrolloRedis, CorreoSmtp
from .infrastructure.repositories import RepositorioUsuariosSqlAlchemy
from .infrastructure.time import GeneradorTokenSeguro, RelojSistema


def crear_correo():
    """SMTP real si MAIL_BACKEND=smtp (producción); si no, la bandeja de desarrollo en Redis (modo actual)."""
    config = current_app.config
    if str(config.get("MAIL_BACKEND") or "").lower() == "smtp":
        return CorreoSmtp(
            host=config["MAIL_SMTP_HOST"],
            puerto=config["MAIL_SMTP_PORT"],
            usuario=config.get("MAIL_SMTP_USER"),
            clave=config.get("MAIL_SMTP_PASSWORD"),
            usar_tls=config.get("MAIL_SMTP_TLS", True),
            remitente=config["MAIL_FROM"],
        )
    return CorreoDesarrolloRedis()


def correo_configurado() -> bool:
    """True solo con SMTP real: la bandeja de desarrollo no entrega nada a la persona."""
    return str(current_app.config.get("MAIL_BACKEND") or "").lower() == "smtp"


def crear_servicio_autenticacion() -> ServicioAutenticacion:
    """Conecta el caso de uso con sus adaptadores de producción."""
    return ServicioAutenticacion(
        repositorio=RepositorioUsuariosSqlAlchemy(db.session),
        emisor_jwt=EmisorJWTFlask(),
        revocador_jwt=RevocadorJWTRedis(),
        correo=crear_correo(),
        auditoria=registrar_auditoria,
        reloj=RelojSistema(),
        generador_token=GeneradorTokenSeguro(),
        frontend_url=current_app.config["FRONTEND_URL"],
        minutos_recuperacion=current_app.config["TOKEN_RECUPERACION_MINUTOS"],
        tiempo_minimo_recuperacion_s=current_app.config["RECUPERAR_TIEMPO_MINIMO_S"],
        correo_configurado=correo_configurado(),
    )


def obtener_limiter():
    """Expone el decorador existente sin acoplar la presentación a extensiones."""
    return limiter


def obtener_correo_desarrollo() -> CorreoDesarrolloRedis:
    """Puerto de soporte exclusivo de la ruta dev, fuera de producción."""
    return CorreoDesarrolloRedis()
