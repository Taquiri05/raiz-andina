"""Casos de uso de Pedidos dependientes de un puerto de operaciones."""
from dataclasses import dataclass
from typing import Any

from app.modules.pedidos.domain.sede import exigir_sede_activa

from .ports import ConsultaSedePedidos, OperacionesPedidos


@dataclass(slots=True)
class PedidosApplicationService:
    """Orquesta el módulo sin importar Flask, ORM ni Socket.IO.

    Durante la migración, el puerto agrupa operaciones heredadas; todas las
    confirmaciones y publicaciones se mantienen en el adaptador SQLAlchemy
    y ocurren después de su commit.
    """

    operaciones: OperacionesPedidos
    sedes: ConsultaSedePedidos | None = None

    def crear_pedido_takeaway(self, datos: dict, usuario_id: int | None = None,
                             intento: str | None = None) -> dict:
        return self.operaciones.crear_pedido_takeaway(datos, usuario_id, intento)

    def crear_pedido(self, datos: dict, usuario_id: int | None = None, intento: str | None = None) -> dict:
        if intento:
            recuperado = self.operaciones.recuperar_checkout(datos, usuario_id, intento)
            if recuperado:
                return recuperado
        # HU-48 CA2: una sede desactivada no recibe pedidos nuevos. Va antes que los productos (409 y no 422).
        # Una sede inexistente no se decide aquí: conserva su comportamiento (422 por productos).
        # Se acepta la carrera de una sede desactivada entre esta lectura y el insert (sin bloqueos).
        if self.sedes is not None:
            exigir_sede_activa(self.sedes.sede_activa(datos["sede_id"]))
        if intento:
            return self.operaciones.crear_pedido(datos, usuario_id, intento)
        return self.operaciones.crear_pedido(datos, usuario_id)

    def actualizar_estado_pedido(self, pedido_id: int, nuevo_estado: str, sede_id: int | None = None, actor_id: int | None = None) -> dict:
        return self.operaciones.actualizar_estado_pedido(pedido_id, nuevo_estado, sede_id, actor_id)

    def cambiar_estado_pedido(self, pedido_id: int, nuevo_estado: str, sede_id: int | None = None, usuario_id: int | None = None, rol: str | None = None) -> dict:
        return self.operaciones.cambiar_estado_pedido(pedido_id, nuevo_estado, sede_id, usuario_id, rol)

    def cancelar_pedidos_pago_vencido(self) -> int:
        return self.operaciones.cancelar_pedidos_pago_vencido()

    def __getattr__(self, nombre: str) -> Any:
        """Compatibilidad gradual para consultas ya expuestas por la fachada."""
        return getattr(self.operaciones, nombre)
