"""Puerto de Cocina hacia la aplicación dueña de los pedidos."""
from typing import Any, Protocol


class ProyeccionPedidosKds(Protocol):
    def listar_pedidos_cocina(self, sede_id: int | None = None) -> list[dict[str, Any]]: ...
    def cambiar_estado_pedido(
        self,
        pedido_id: int,
        nuevo_estado: str,
        sede_id: int | None = None,
        usuario_id: int | None = None,
        rol: str | None = None,
    ) -> dict[str, Any]: ...
