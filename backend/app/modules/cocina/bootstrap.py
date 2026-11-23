"""Composition root del módulo Cocina."""
from .application.service import ServicioCocina
from .infrastructure.pedidos import PedidosKdsAplicacion


def crear_servicio_cocina() -> ServicioCocina:
    return ServicioCocina(PedidosKdsAplicacion())
