"""Punto de entrada RQ Scheduler para conciliación de Pagos."""
import os

from app.modules.pagos.workflow_bootstrap import crear_servicio_pagos


def ejecutar_conciliacion_pagos() -> dict:
    """Crea contexto Flask y ejecuta la conciliación periódica (ESC-08)."""
    from app import create_app

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return crear_servicio_pagos().conciliar_pagos_pendientes()


def enviar_comprobante_pago(pago_id: int) -> str:
    """Tarea RQ (HU-29): envía el comprobante por correo. Si falla, RQ la reintenta (3 veces, espera creciente)."""
    from app import create_app
    from app.modules.pagos.comprobante_bootstrap import crear_servicio_comprobantes

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return crear_servicio_comprobantes().enviar_por_correo(pago_id)


def enviar_correo_reembolso(pago_id: int) -> str:
    """Tarea RQ (RF-PAG-06): confirma el reembolso al cliente por correo; RQ la reintenta si el proveedor falla."""
    from app import create_app
    from app.modules.pagos.comprobante_bootstrap import crear_servicio_comprobantes

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return crear_servicio_comprobantes().enviar_correo_reembolso(pago_id)


def ejecutar_reintento_reembolsos_tardios() -> dict:
    """Tarea periódica (V18, cada 2 min): reintenta el reembolso de pagos tardíos con tope de intentos."""
    from app import create_app
    from app.modules.pagos.reembolso_bootstrap import crear_reintentador_reembolsos

    app = create_app(os.getenv("FLASK_ENV", "production"))
    with app.app_context():
        return crear_reintentador_reembolsos().ejecutar()
