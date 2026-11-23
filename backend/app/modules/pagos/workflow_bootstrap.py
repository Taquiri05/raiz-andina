"""Composition root de los casos de uso operativos de Pagos."""
from flask import current_app

from app.bootstrap import build_core_dependencies
from app.extensions import db, get_redis
from app.modules.inventario.infrastructure.repositories import SqlAlchemyOperacionesInventario
from app.modules.menu.bootstrap import crear_servicio_menu
from app.services.auditoria_service import registrar_auditoria
from app.modules.pagos.infrastructure.limitador import LimitadorFrecuenciaRedis
from app.modules.pagos.infrastructure.gateway import obtener_pasarela_pago
from app.modules.pagos.application.service import PagosApplicationService
from app.modules.pagos.infrastructure.workflow_uow import (
    SqlAlchemyPagosOperativosUnitOfWork,
)


def crear_servicio_pagos() -> PagosApplicationService:
    """Arma los casos de uso con los adaptadores de la app actual.

    La importación de la fachada de pasarela será reemplazada por el
    adaptador dentro de infraestructura en el siguiente commit; aquí queda
    concentrada para que presentación y aplicación no conozcan Flask.
    """
    dependencias = build_core_dependencies()
    max_intentos = max(
        int(current_app.config.get("PAGOS_CONCILIACION_MAX_INTENTOS", 5)), 1
    )
    return PagosApplicationService(
        uow_factory=lambda: SqlAlchemyPagosOperativosUnitOfWork(
            db.session,
            dependencias.event_publisher,
            inventario=SqlAlchemyOperacionesInventario(
                db.session, crear_servicio_menu(), registrar_auditoria
            ),
        ),
        gateway_provider=obtener_pasarela_pago,
        clock=dependencias.clock,
        max_intentos_conciliacion=max_intentos,
        limitador=LimitadorFrecuenciaRedis(get_redis()),
    )
