"""Configuración del adaptador de pago activo.

El contrato pertenece a aplicación; esta fábrica técnica solo resuelve la
clase configurada y la deja disponible para el composition root de Flask.
"""
from importlib import import_module

from flask import Flask, current_app

from app.modules.pagos.application.ports import PagoGateway


def configurar_pasarela_pago(app: Flask, pasarela: PagoGateway) -> None:
    """Inyecta la pasarela elegida en una instancia Flask."""
    app.extensions["pasarela_pago"] = pasarela


def crear_pasarela_configurada(ruta_clase: str) -> PagoGateway:
    """Construye el adaptador indicado por ``PAGO_GATEWAY_CLASS``."""
    modulo, separador, nombre_clase = ruta_clase.rpartition(".")
    if not modulo or not separador or not nombre_clase:
        raise RuntimeError("PAGO_GATEWAY_CLASS debe ser una ruta Python de clase válida.")

    try:
        clase_pasarela = getattr(import_module(modulo), nombre_clase)
        pasarela = clase_pasarela()
    except (ImportError, AttributeError, TypeError) as error:
        raise RuntimeError(
            f"No se pudo cargar la pasarela de pago configurada: {ruta_clase}."
        ) from error

    if not isinstance(pasarela, PagoGateway):
        raise RuntimeError(
            f"La clase configurada no implementa PasarelaPago: {ruta_clase}."
        )
    return pasarela


def obtener_pasarela_pago() -> PagoGateway:
    """Devuelve la pasarela de la aplicación actual."""
    pasarela = current_app.extensions.get("pasarela_pago")
    if pasarela is None:
        raise RuntimeError("No hay una pasarela de pago configurada para esta aplicación.")
    return pasarela
