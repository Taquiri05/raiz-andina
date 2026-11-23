"""Puertos de entrada de las tareas periódicas de Reservas."""
import os

from app.modules.reservas.bootstrap import crear_servicio_reservas


def cancelar_reservas_no_show() -> int:
    """Cancela las reservas sin llegada pasada la tolerancia (HU-39 CA3)."""
    return crear_servicio_reservas().cancelar_no_show_vencidas()


def ejecutar_cancelacion_no_show() -> int:
    """Entrada de RQ Scheduler; crea su contexto de aplicación propio."""
    from app import create_app

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return cancelar_reservas_no_show()
