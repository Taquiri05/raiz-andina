"""Composition root de la anulación en origen de pagos pendientes (V18, parte C)."""
from flask import current_app

from app.extensions import db
from app.modules.pagos.application.anulacion import AnularPagosPendientes
from app.modules.pagos.infrastructure import mercadopago_gateway
from app.modules.pagos.infrastructure.reembolso_gateway import (
    AnulacionMercadoPago,
    AnulacionSimulada,
    SelectorAnulacionPasarela,
    parsear_timeout,
)
from app.modules.pagos.infrastructure.reembolso_repository import SqlAlchemyRepositorioReembolsos


def obtener_selector_anulacion():
    """Las pruebas pueden inyectar su selector en `app.extensions['selector_anulacion']`."""
    inyectado = current_app.extensions.get("selector_anulacion")
    if inyectado is not None:
        return inyectado
    mercado_pago = AnulacionMercadoPago(
        cabeceras=mercadopago_gateway._headers,
        timeout=parsear_timeout(current_app.config.get("MP_REEMBOLSO_TIMEOUT_S")),
    )
    return SelectorAnulacionPasarela(
        lambda: current_app.config.get("ENTORNO", "development"), mercado_pago, AnulacionSimulada()
    )


def crear_anulador_pagos_pendientes() -> AnularPagosPendientes:
    return AnularPagosPendientes(SqlAlchemyRepositorioReembolsos(db.session), obtener_selector_anulacion())
