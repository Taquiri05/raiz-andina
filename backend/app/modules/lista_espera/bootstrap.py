"""Composition root del módulo Lista de espera."""
import logging
from datetime import date

from app.core.events import publish, subscribe
from app.extensions import db, limiter

from .application.service import ServicioListaEspera
from .infrastructure.conversion import MarcadorConversionListaEspera
from .infrastructure.repositories import RepositorioListaEsperaSqlAlchemy
from .infrastructure.reservas import ReservasPorPuerto

logger = logging.getLogger(__name__)


def crear_servicio_lista_espera() -> ServicioListaEspera:
    return ServicioListaEspera(
        RepositorioListaEsperaSqlAlchemy(db.session), ReservasPorPuerto(), publicar=publish
    )


def crear_marcador_conversion() -> MarcadorConversionListaEspera:
    """Lo usa Reservas para marcar CONVERTIDA en la misma transacción de reservar."""
    return MarcadorConversionListaEspera(crear_servicio_lista_espera())


def obtener_limiter():
    """Límite de peticiones compartido; la presentación no importa extensiones directamente."""
    return limiter


def _al_cambiar_disponibilidad(datos: dict) -> None:
    """Consume `disponibilidad_reservas_cambiada`.

    Un fallo se registra y NO se propaga: la cancelación o el No-show que lo originó ya se
    confirmó y su respuesta no cambia.
    """
    try:
        fecha = datos.get("fecha")
        crear_servicio_lista_espera().procesar_liberacion(
            datos["sede_id"], date.fromisoformat(fecha) if fecha else None
        )
    except Exception as error:  # noqa: BLE001
        logger.error("Lista de espera: falló al procesar la liberación (%s).", type(error).__name__)


def registrar_suscriptores() -> None:
    subscribe("disponibilidad_reservas_cambiada", _al_cambiar_disponibilidad)
