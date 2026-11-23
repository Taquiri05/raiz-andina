"""Puertos de entrada de la tarea periódica de la lista de espera."""
import os

from app.modules.lista_espera.bootstrap import crear_servicio_lista_espera


def procesar_lista_espera() -> dict:
    """Expira entradas vencidas y avisa donde haya mesa libre (red de seguridad de los eventos)."""
    return crear_servicio_lista_espera().ejecutar_ciclo()


def ejecutar_ciclo_lista_espera() -> dict:
    """Entrada de RQ Scheduler; crea su contexto de aplicación propio."""
    from app import create_app

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return procesar_lista_espera()
