"""Puntos de entrada de tareas en segundo plano de Pedidos."""
import os

from app.modules.pedidos.bootstrap import (
    crear_alertador_pedidos_demorados,
    ejecutar_cancelacion_pedidos_vencidos,
)


def cancelar_pedidos_pago_vencido() -> int:
    """Cancela pedidos pendientes mediante el caso de uso del módulo."""
    return ejecutar_cancelacion_pedidos_vencidos()


def ejecutar_cancelacion_automatica() -> int:
    """Entrada de RQ Scheduler; crea su contexto de aplicación propio."""
    from app import create_app

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return cancelar_pedidos_pago_vencido()


def alertar_pedidos_demorados() -> int:
    """Emite una alerta por cada pedido que superó su umbral (RF-PED-11)."""
    return crear_alertador_pedidos_demorados().ejecutar()


def ejecutar_alerta_pedidos_demorados() -> int:
    """Entrada de RQ Scheduler; crea su contexto de aplicación propio."""
    from app import create_app

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return alertar_pedidos_demorados()
