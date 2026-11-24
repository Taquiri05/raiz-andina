"""Composition root de las rutas de soporte de desarrollo."""
from app.core.application.soporte import ServicioSoporteDesarrollo
from app.core.infrastructure.soporte import OperacionesSoporteDesarrolloSqlAlchemy


def crear_servicio_soporte_desarrollo() -> ServicioSoporteDesarrollo:
    return ServicioSoporteDesarrollo(OperacionesSoporteDesarrolloSqlAlchemy())
