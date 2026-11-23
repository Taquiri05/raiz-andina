"""Fachada temporal de Cloudinary para consumidores heredados.

El SDK y las reglas de validación pertenecen ahora a la infraestructura del
módulo Menú. Se conserva este import para no romper rutas y pruebas antiguas.
"""
from app.modules.menu.infrastructure.cloudinary_storage import (
    CARPETA,
    TAMANO_MAXIMO_BYTES,
    TIPOS_PERMITIDOS,
    eliminar_imagen,
    subir_imagen,
    validar_archivo,
)

# Nombre privado histórico usado por pruebas externas al módulo.
_validar_archivo = validar_archivo

__all__ = (
    "CARPETA",
    "TAMANO_MAXIMO_BYTES",
    "TIPOS_PERMITIDOS",
    "_validar_archivo",
    "eliminar_imagen",
    "subir_imagen",
)
