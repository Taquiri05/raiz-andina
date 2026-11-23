"""Composition root de Fidelización."""
from app.bootstrap import build_core_dependencies
from app.extensions import db
from app.services.auditoria_service import registrar_auditoria

from .application.service import ReservarCupon, ServicioFidelizacion
from .infrastructure.repositories import CuponesSqlAlchemy
from .infrastructure.uow import SqlAlchemyFidelizacionUnitOfWork


def crear_servicio_fidelizacion() -> ServicioFidelizacion:
    dependencias = build_core_dependencies()
    return ServicioFidelizacion(
        lambda: SqlAlchemyFidelizacionUnitOfWork(db.session, dependencias.event_publisher),
        dependencias.clock,
        registrar_auditoria,
    )


def crear_reservador_cupones() -> ReservarCupon:
    """Puerto de Pedidos: opera dentro de la transacción del pedido, sin confirmarla."""
    return ReservarCupon(CuponesSqlAlchemy(db.session), build_core_dependencies().clock)
