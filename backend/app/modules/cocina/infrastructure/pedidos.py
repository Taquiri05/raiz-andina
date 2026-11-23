"""Adaptador del puerto KDS al caso de uso público del módulo Pedidos."""
from app.modules.pedidos.bootstrap import crear_servicio_pedidos


class PedidosKdsAplicacion:
    """Cocina no accede a modelos ni a tablas de Pedidos directamente."""

    def listar_pedidos_cocina(self, sede_id: int | None = None):
        return crear_servicio_pedidos().listar_pedidos_cocina(sede_id)

    def cambiar_estado_pedido(self, pedido_id, nuevo_estado, sede_id=None, usuario_id=None, rol=None):
        return crear_servicio_pedidos().cambiar_estado_pedido(
            pedido_id, nuevo_estado, sede_id=sede_id, usuario_id=usuario_id, rol=rol
        )
