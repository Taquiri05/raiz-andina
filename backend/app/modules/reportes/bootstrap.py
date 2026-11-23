"""Composition root de Reportes."""
from flask import current_app

from app.bootstrap import build_core_dependencies
from app.extensions import db, get_redis

from .application.exportaciones_async import ServicioExportacionesAsincronas
from .application.service import ServicioReportes
from .infrastructure.exportaciones_async import (
    AlmacenExportacionesRedis,
    EncoladorExportacionesFakeRq,
    EncoladorExportacionesRq,
)
from .infrastructure.exportadores import ExportadorReportesArchivos
from .infrastructure.repositories import RepositorioReportesSqlAlchemy


def crear_servicio_reportes() -> ServicioReportes:
    """Conecta los casos de uso de solo lectura con la persistencia de producción."""
    return ServicioReportes(
        RepositorioReportesSqlAlchemy(db.session),
        build_core_dependencies().clock,
        ExportadorReportesArchivos(),
    )


def crear_servicio_exportaciones_asincronas() -> ServicioExportacionesAsincronas:
    """Conecta el caso de uso a RQ real o a la cola RQ en memoria de E2E."""
    app = current_app._get_current_object()
    encolador = (
        EncoladorExportacionesFakeRq(app)
        if app.config.get("USE_FAKE_REDIS")
        else EncoladorExportacionesRq(app.config["REDIS_URL"])
    )
    return ServicioExportacionesAsincronas(AlmacenExportacionesRedis(get_redis()), encolador)
