"""Fachada compatible del módulo Menú.

Los casos de uso y los adaptadores viven en ``app.modules.menu``. Este
módulo conserva los imports históricos de rutas y pruebas durante la
migración gradual del monolito.
"""
from importlib import import_module

from app.modules.menu.bootstrap import crear_servicio_menu
from app.modules.menu.infrastructure.carta_cache import (
    CLAVE_CACHE_ACIERTOS as _CLAVE_CACHE_ACIERTOS,
    CLAVE_CACHE_FALLOS as _CLAVE_CACHE_FALLOS,
    CLAVE_SEDES_CACHEADAS as _CLAVE_SEDES_CACHEADAS,
    PREFIJO_CACHE_CARTA as _PREFIJO_CACHE_CARTA,
    TTL_CACHE_CARTA_SEGUNDOS,
    clave_cache_carta as _clave_cache_carta,
)
from app.services import cloudinary_service

SEDE_ID_DEFECTO = 1

def get_redis():
    """Compatibilidad para los doubles heredados de Redis."""
    return import_module("app.extensions").get_redis()


def _servicio():
    """Inyecta los doubles que las pruebas heredadas siguen parcheando."""
    return crear_servicio_menu(
        redis_provider=get_redis,
        almacenamiento_imagenes=cloudinary_service,
    )


def _consultar_carta_publica_sede(sede_id: int) -> list[dict]:
    return _servicio().operaciones.consultar_carta_publica_sede(sede_id)


def listar_categorias_publicas(sede_id=None):
    return _servicio().listar_categorias_publicas(sede_id, _consultar_carta_publica_sede)


def listar_categorias_admin():
    return _servicio().listar_categorias_admin()


def crear_categoria(datos, actor_id=None):
    return _servicio().crear_categoria(datos, actor_id)


def actualizar_categoria(categoria_id, datos, actor_id=None):
    return _servicio().actualizar_categoria(categoria_id, datos, actor_id)


def eliminar_categoria(categoria_id, actor_id=None):
    return _servicio().eliminar_categoria(categoria_id, actor_id)


def listar_platillos(categoria_id=None, activo=None, sede_id=None):
    return _servicio().listar_platillos(categoria_id, activo, sede_id)


def listar_platillos_publicos(categoria_id=None, sede_id=None):
    return _servicio().listar_platillos(categoria_id, True, sede_id)


def crear_platillo(datos, sede_id=None, actor_id=None):
    return _servicio().crear_platillo(datos, sede_id, actor_id)


def actualizar_platillo(platillo_id, datos, sede_id=None, actor_id=None):
    return _servicio().actualizar_platillo(platillo_id, datos, sede_id, actor_id)


def cambiar_visibilidad_platillo(platillo_id, activo, sede_id=None, actor_id=None):
    return _servicio().cambiar_visibilidad_platillo(platillo_id, activo, sede_id, actor_id)


def marcar_agotado_manual(platillo_id, agotado, sede_id=None, actor_id=None):
    return _servicio().marcar_agotado_manual(platillo_id, agotado, sede_id, actor_id)


def subir_imagen_platillo(platillo_id, archivo, sede_id=None, actor_id=None):
    return _servicio().subir_imagen_platillo(platillo_id, archivo, sede_id, actor_id)


def invalidar_cache_carta_sede(sede_id):
    return _servicio().invalidar_cache_carta_sede(sede_id)


def invalidar_cache_carta_todas_las_sedes():
    return _servicio().invalidar_cache_carta_todas_las_sedes()


def metricas_cache_carta():
    return _servicio().metricas_cache_carta()
