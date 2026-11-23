"""Reglas puras del dominio de Pedidos."""

from .demora import (
    ESTADOS_ALERTABLES,
    EVENTO_PEDIDO_DEMORADO,
    UMBRAL_POR_DEFECTO_MIN,
    PedidoEnCurso,
    esta_demorado,
    evento_pedido_demorado,
    minutos_de_demora,
    normalizar_umbral,
)
from .estados import puede_transicionar

__all__ = (
    "ESTADOS_ALERTABLES",
    "EVENTO_PEDIDO_DEMORADO",
    "UMBRAL_POR_DEFECTO_MIN",
    "PedidoEnCurso",
    "esta_demorado",
    "evento_pedido_demorado",
    "minutos_de_demora",
    "normalizar_umbral",
    "puede_transicionar",
)
