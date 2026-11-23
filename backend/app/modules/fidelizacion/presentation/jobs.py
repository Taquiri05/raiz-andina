"""Tarea diaria de Fidelización: recalcula niveles (RN-09) y vence cupones."""
import os

from app.modules.fidelizacion.bootstrap import crear_servicio_fidelizacion


def recalcular_niveles() -> dict:
    return crear_servicio_fidelizacion().recalcular_niveles()


def ejecutar_recalculo_niveles() -> dict:
    """Entrada de RQ Scheduler; crea su contexto de aplicación propio."""
    from app import create_app

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return recalcular_niveles()
