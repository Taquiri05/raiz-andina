"""Casos de uso KDS sobre el puerto público de Pedidos."""
from dataclasses import dataclass
from typing import Any

from app.modules.cocina.domain.tablero import proyectar_pedido_kds, validar_actor_kds, validar_avance_cocina

from .ports import ProyeccionPedidosKds


@dataclass(slots=True)
class ServicioCocina:
    pedidos: ProyeccionPedidosKds

    def listar_tablero(self, sede_id: int | None, rol: str | None) -> list[dict[str, Any]]:
        validar_actor_kds(rol)
        return [proyectar_pedido_kds(pedido) for pedido in self.pedidos.listar_pedidos_cocina(sede_id)]

    def avanzar_pedido(
        self,
        pedido_id: int,
        nuevo_estado: str,
        sede_id: int | None,
        usuario_id: int | None,
        rol: str | None,
    ) -> dict[str, Any]:
        """Reutiliza la máquina de estados y auditoría que pertenecen a Pedidos."""
        validar_avance_cocina(rol, nuevo_estado)
        return self.pedidos.cambiar_estado_pedido(
            pedido_id, nuevo_estado, sede_id=sede_id, usuario_id=usuario_id, rol=rol
        )
