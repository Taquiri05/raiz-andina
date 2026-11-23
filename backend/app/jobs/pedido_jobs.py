"""Fachada compatible del job de Pedidos."""
from app.modules.pedidos.presentation.jobs import (
    alertar_pedidos_demorados,
    cancelar_pedidos_pago_vencido,
    ejecutar_alerta_pedidos_demorados,
    ejecutar_cancelacion_automatica,
)

MOTIVO_CANCELACION = "Pago no confirmado en el tiempo límite"

__all__ = (
    "MOTIVO_CANCELACION",
    "alertar_pedidos_demorados",
    "cancelar_pedidos_pago_vencido",
    "ejecutar_alerta_pedidos_demorados",
    "ejecutar_cancelacion_automatica",
)
