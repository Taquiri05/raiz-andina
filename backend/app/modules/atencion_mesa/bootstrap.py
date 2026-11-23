"""Composition root de Atención en mesa: aquí se cablean los adaptadores de otros módulos."""
from app.bootstrap import build_core_dependencies
from app.extensions import db
from app.modules.inventario.infrastructure.repositories import SqlAlchemyOperacionesInventario
from app.modules.menu.bootstrap import crear_servicio_menu
from app.services.auditoria_service import registrar_auditoria

from .application.service import ServicioAtencionMesa
from .infrastructure.uow import SqlAlchemyAtencionMesaUnitOfWork


def crear_servicio_atencion_mesa() -> ServicioAtencionMesa:
    dependencias = build_core_dependencies()

    def uow_factory() -> SqlAlchemyAtencionMesaUnitOfWork:
        inventario = SqlAlchemyOperacionesInventario(
            db.session, crear_servicio_menu(), registrar_auditoria
        )
        return SqlAlchemyAtencionMesaUnitOfWork(
            db.session, dependencias.event_publisher, inventario
        )

    return ServicioAtencionMesa(uow_factory, dependencias.clock, registrar_auditoria)
