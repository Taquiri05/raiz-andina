"""Composition root de Inventario."""
from app.extensions import db
from app.modules.menu.bootstrap import crear_servicio_menu
from app.services.auditoria_service import registrar_auditoria

from .application.service import InventarioApplicationService
from .infrastructure.repositories import SqlAlchemyOperacionesInventario


def crear_servicio_inventario() -> InventarioApplicationService:
    """Conecta aplicación con ORM, Menú y auditoría en el borde externo."""
    return InventarioApplicationService(
        SqlAlchemyOperacionesInventario(db.session, crear_servicio_menu(), registrar_auditoria)
    )
