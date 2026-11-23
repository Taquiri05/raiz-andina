"""Composition root del reembolso de pagos (HU-30): único lugar que conoce Flask y SQLAlchemy."""
import logging

from flask import current_app

from app.bootstrap import build_core_dependencies
from app.core.events import publish, subscribe
from app.extensions import db
from app.modules.pagos.application.devolucion_manual import RegistrarDevolucionManual
from app.modules.pagos.application.pago_tardio import ProcesarPagoTardio, ReintentarReembolsosTardios
from app.modules.pagos.application.reembolso import ServicioReembolsos
from app.modules.pagos.infrastructure import mercadopago_gateway
from app.modules.pagos.infrastructure.reembolso_gateway import (
    ReembolsoMercadoPago,
    ReembolsoSimulado,
    SelectorPasarelaReembolso,
    parsear_timeout,
)
from app.modules.pagos.infrastructure.reembolso_repository import SqlAlchemyRepositorioReembolsos
from app.services.auditoria_service import registrar_auditoria


def obtener_selector():
    """Las pruebas pueden inyectar su propio selector en `app.extensions['selector_reembolso']`."""
    inyectado = current_app.extensions.get("selector_reembolso")
    if inyectado is not None:
        return inyectado
    mercado_pago = ReembolsoMercadoPago(
        cabeceras=mercadopago_gateway._headers,
        timeout=parsear_timeout(current_app.config.get("MP_REEMBOLSO_TIMEOUT_S")),
    )
    return SelectorPasarelaReembolso(
        lambda: current_app.config.get("ENTORNO", "development"), mercado_pago, ReembolsoSimulado()
    )


def crear_servicio_reembolsos() -> ServicioReembolsos:
    from app.modules.pedidos.bootstrap import crear_cancelacion_comun

    return ServicioReembolsos(
        repositorio=SqlAlchemyRepositorioReembolsos(db.session),
        selector=obtener_selector(),
        cancelacion=crear_cancelacion_comun(),
        clock=build_core_dependencies().clock,
        publicar=publish,
        auditar=registrar_auditoria,
    )


logger = logging.getLogger(__name__)


def _config(nombre: str, defecto: int) -> int:
    return int(current_app.config.get(nombre, defecto))


def crear_procesador_pago_tardio() -> ProcesarPagoTardio:
    return ProcesarPagoTardio(
        repositorio=SqlAlchemyRepositorioReembolsos(db.session),
        reembolsos=crear_servicio_reembolsos(),
        clock=build_core_dependencies().clock,
        publicar=publish,
        max_intentos=_config("REEMBOLSO_REINTENTOS_MAX", 5),
    )


def crear_reintentador_reembolsos() -> ReintentarReembolsosTardios:
    return ReintentarReembolsosTardios(
        repositorio=SqlAlchemyRepositorioReembolsos(db.session),
        procesar=crear_procesador_pago_tardio(),
        clock=build_core_dependencies().clock,
        max_intentos=_config("REEMBOLSO_REINTENTOS_MAX", 5),
        limite_por_ciclo=_config("REEMBOLSO_JOB_LIMITE", 20),
        holgura_segundos=_config("REEMBOLSO_JOB_HOLGURA_S", 60),
    )


def crear_devolucion_manual() -> RegistrarDevolucionManual:
    from app.modules.pedidos.bootstrap import crear_cancelacion_comun

    return RegistrarDevolucionManual(
        repositorio=SqlAlchemyRepositorioReembolsos(db.session),
        clock=build_core_dependencies().clock,
        auditar=registrar_auditoria,
        cancelacion=crear_cancelacion_comun(),
        publicar=publish,
    )


def _al_detectar_pago_tardio(datos: dict) -> None:
    """Suscriptor de `pago_tardio_detectado` (se publica tras el commit, dentro del request del webhook): intenta el
    reembolso de inmediato con el tiempo de espera corto de la pasarela. Si falla, lo cubre el job de reintento."""
    try:
        crear_procesador_pago_tardio().ejecutar(int(datos["pago_id"]))
    except Exception:  # noqa: BLE001
        logger.exception("Falló el reembolso inmediato del pago tardío %s; lo recogerá el job", datos.get("pago_id"))


def registrar_suscriptores() -> None:
    subscribe("pago_tardio_detectado", _al_detectar_pago_tardio)
