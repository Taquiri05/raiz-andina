"""Composition root del módulo Menú."""
from collections.abc import Callable
from typing import Any

from flask import current_app

from app.bootstrap import build_core_dependencies
from app.extensions import db, get_redis
from app.services.auditoria_service import registrar_auditoria

from .application.consulta import ConsultarProductosVigentes
from .application.destacados import GestionDestacados
from .application.opiniones import GestionOpiniones
from .infrastructure.opiniones_repository import SqlAlchemyOpiniones
from .infrastructure.destacados_repository import SqlAlchemyDestacados
from .application.service import MenuApplicationService
from .infrastructure.lectura_productos import SqlAlchemyLecturaProductos
from .infrastructure.carta_cache import RedisCartaCache
from .infrastructure.cloudinary_storage import CloudinaryAlmacenamientoImagenes
from .infrastructure.repositories import SqlAlchemyOperacionesMenu
from .application.mas_vendidos import DestacadosMasVendidos


def crear_servicio_menu(
    *,
    redis_provider: Callable[[], object] | None = None,
    almacenamiento_imagenes: Any | None = None,
    auditoria: Callable[..., None] | None = None,
) -> MenuApplicationService:
    """Conecta puertos a adaptadores de infraestructura de la aplicación."""
    operaciones = SqlAlchemyOperacionesMenu(
        db.session,
        RedisCartaCache(redis_provider or get_redis),
        almacenamiento_imagenes or CloudinaryAlmacenamientoImagenes(),
        auditoria or registrar_auditoria,
        DestacadosMasVendidos(
            current_app.extensions["consulta_mas_vendidos"],
            RedisCartaCache(redis_provider or get_redis),
            build_core_dependencies().clock,
        ),
    )
    return MenuApplicationService(operaciones)


def crear_consulta_productos() -> ConsultarProductosVigentes:
    """Lectura de solo consulta del catálogo vigente para otros módulos."""
    return ConsultarProductosVigentes(SqlAlchemyLecturaProductos(db.session))


def crear_gestion_destacados(
    *, redis_provider: Callable[[], object] | None = None, auditoria: Callable[..., None] | None = None
) -> GestionDestacados:
    """Etiquetas y plato recomendado del día (HU-13, HU-14)."""
    cache = RedisCartaCache(redis_provider or get_redis)
    return GestionDestacados(
        repositorio=SqlAlchemyDestacados(db.session),
        clock=build_core_dependencies().clock,
        auditar=auditoria or registrar_auditoria,
        invalidar_carta=cache.invalidar_sede,
    )


def crear_gestion_opiniones(*, redis_provider: Callable[[], object] | None = None) -> GestionOpiniones:
    """Favoritos y calificaciones (HU-15, HU-16)."""
    cache = RedisCartaCache(redis_provider or get_redis)
    return GestionOpiniones(
        repositorio=SqlAlchemyOpiniones(db.session),
        clock=build_core_dependencies().clock,
        invalidar_carta=cache.invalidar_sede,
    )
