"""Composition root del módulo Reservas."""
from app.core.events import publish
from app.extensions import db, limiter
from app.services.auditoria_service import registrar_auditoria

from .application.service import ServicioReservas
from .infrastructure.repositories import RepositorioReservasSqlAlchemy


def crear_servicio_reservas() -> ServicioReservas:
    """Conecta los casos de uso con la persistencia de producción."""
    from app.modules.lista_espera.bootstrap import crear_marcador_conversion  # import perezoso: evita el ciclo

    return ServicioReservas(
        RepositorioReservasSqlAlchemy(db.session),
        publicar=publish,
        conversion=crear_marcador_conversion(),
        publicar_disponibilidad=lambda datos: publish("disponibilidad_reservas_cambiada", datos),
        auditoria=registrar_auditoria,
    )


def obtener_limiter():
    """Límite de peticiones compartido; la presentación no importa extensiones directamente."""
    return limiter
