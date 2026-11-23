"""Configuración del SDK de Cloudinary, propiedad de Menú."""
import cloudinary
from flask import Flask


def inicializar_cloudinary(app: Flask) -> None:
    """Configura el proveedor de imágenes con las credenciales de la app."""
    cloudinary.config(
        cloud_name=app.config.get("CLOUDINARY_CLOUD_NAME"),
        api_key=app.config.get("CLOUDINARY_API_KEY"),
        api_secret=app.config.get("CLOUDINARY_API_SECRET"),
        secure=True,
    )
