"""Adaptador Cloudinary detrás del puerto de almacenamiento de imágenes."""
import logging

from cloudinary import uploader as cloudinary_uploader
from flask import current_app, has_app_context

from app.utils.exceptions import ServiceError

logger = logging.getLogger(__name__)

TIPOS_PERMITIDOS = {"image/jpeg", "image/png", "image/webp"}
TAMANO_MAXIMO_BYTES = 5 * 1024 * 1024
CARPETA = "raiz-andina/productos"


def validar_archivo(archivo) -> None:
    """Rechaza formato y tamaño inválidos antes de tocar el proveedor externo."""
    if archivo is None or not archivo.filename:
        raise ServiceError("Debe adjuntar una imagen.", 400, campo="imagen")
    if archivo.mimetype not in TIPOS_PERMITIDOS:
        raise ServiceError(
            "Formato de imagen no válido. Use JPG, PNG o WebP.", 400, campo="imagen"
        )
    archivo.stream.seek(0, 2)
    tamano = archivo.stream.tell()
    archivo.stream.seek(0)
    if tamano > TAMANO_MAXIMO_BYTES:
        raise ServiceError("La imagen supera el tamaño máximo de 5MB.", 400, campo="imagen")


def eliminacion_remota_habilitada() -> bool:
    """Solo True con CLOUDINARY_ELIMINACION_REMOTA activada: por defecto no se borra nada en la nube."""
    return has_app_context() and current_app.config.get("CLOUDINARY_ELIMINACION_REMOTA") is True


class CloudinaryAlmacenamientoImagenes:
    """Único adaptador del sistema que conversa con el SDK de Cloudinary."""

    def subir_imagen(self, archivo, carpeta: str = CARPETA) -> tuple[str, str]:
        validar_archivo(archivo)
        resultado = cloudinary_uploader.upload(archivo, folder=carpeta)
        return resultado["secure_url"], resultado["public_id"]

    def eliminar_imagen(self, public_id: str) -> None:
        if not public_id:
            return
        if not eliminacion_remota_habilitada():
            logger.info("Eliminación remota deshabilitada: la imagen se conserva en Cloudinary.")
            return
        cloudinary_uploader.destroy(public_id)


_almacenamiento = CloudinaryAlmacenamientoImagenes()


def subir_imagen(archivo) -> tuple[str, str]:
    """Compatibilidad funcional para composición y pruebas heredadas."""
    return _almacenamiento.subir_imagen(archivo)


def eliminar_imagen(public_id: str) -> None:
    """Compatibilidad funcional para composición y pruebas heredadas."""
    _almacenamiento.eliminar_imagen(public_id)
