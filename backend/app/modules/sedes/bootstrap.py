"""Composition root del módulo Sedes."""
from app.extensions import db
from app.services.auditoria_service import registrar_auditoria

from .application.service import ServicioSedes
from .infrastructure.repositories import RepositorioSedesSqlAlchemy


def crear_servicio_sedes() -> ServicioSedes:
    """Conecta casos de uso con sus adaptadores de producción."""
    return ServicioSedes(RepositorioSedesSqlAlchemy(db.session), registrar_auditoria, _AlmacenPortadas(), _sembrar_categorias_iniciales)


def _sembrar_categorias_iniciales(sede_id: int) -> None:
    """Toda sede nueva nace con las 7 categorías iniciales (Menú es el dueño de las categorías)."""
    from app.modules.menu.bootstrap import crear_servicio_menu

    crear_servicio_menu().sembrar_categorias_iniciales(sede_id)


class _AlmacenPortadas:
    """Reutiliza el adaptador Cloudinary de Menú (mismas validaciones de tipo y tamaño) con otra carpeta."""

    def subir_imagen(self, archivo, carpeta):
        from app.modules.menu.infrastructure.cloudinary_storage import CloudinaryAlmacenamientoImagenes

        return CloudinaryAlmacenamientoImagenes().subir_imagen(archivo, carpeta)

    def eliminar_imagen(self, public_id):
        from app.modules.menu.infrastructure.cloudinary_storage import CloudinaryAlmacenamientoImagenes

        CloudinaryAlmacenamientoImagenes().eliminar_imagen(public_id)
