"""Tarea periódica de Atención en mesa: reconcilia el estado de las mesas (RN-20)."""
import os

from app.modules.atencion_mesa.bootstrap import crear_servicio_atencion_mesa


def reconciliar_mesas() -> int:
    return crear_servicio_atencion_mesa().reconciliar_mesas()


def ejecutar_reconciliacion_mesas() -> int:
    """Entrada de RQ Scheduler; crea su contexto de aplicación propio."""
    from app import create_app

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return reconciliar_mesas()
