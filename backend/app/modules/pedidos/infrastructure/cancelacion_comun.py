"""Cancelación común de un pedido (HU-24, HU-30): UN solo lugar que aplica CANCELADO.

La usan el reembolso del administrador y la cancelación del cliente. Trabaja DENTRO de la transacción que ya
abrió quien la llama (no hace commit): bloquea el pedido `FOR UPDATE`, lo pasa a CANCELADO, registra el
historial y, si se pide, revierte el stock (`revertir_venta` es un no-op idempotente si no hubo venta).
Devuelve el payload de `pedido_estado_cambiado`, que quien llama publica DESPUÉS del commit (de ahí la
devolución del cupón, que escucha Fidelización).
"""
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import lazyload

from app.core.domain.tiempo import ahora_columna
from app.models.pedido import Pedido
from app.models.pedido_historial_estado import PedidoHistorialEstado
from app.modules.pedidos.domain.errores import ErrorPedidos
from app.modules.pedidos.infrastructure.operaciones import _datos_evento_pedido

MENSAJE_SOLO_RECIBIDO = "Solo se puede cancelar un pedido en estado 'RECIBIDO'."


class CancelacionComunSql:
    def __init__(self, session: Any, revertir_venta: Callable[[Any, int | None], Any]) -> None:
        self._session = session
        self._revertir_venta = revertir_venta

    def cancelar(
        self,
        pedido_id: int,
        motivo: str,
        actor_id: int | None,
        revertir_stock: bool,
        exigir_estado: str | None = None,
    ) -> dict[str, Any]:
        pedido = self._session.execute(
            select(Pedido)
            .options(lazyload(Pedido.detalles))  # sin unir las líneas: solo se bloquea la fila del pedido
            .where(Pedido.id == pedido_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if pedido is None:
            raise ErrorPedidos("Pedido no encontrado.", 404)
        if exigir_estado is not None and pedido.estado != exigir_estado:
            raise ErrorPedidos(MENSAJE_SOLO_RECIBIDO, 422)
        if not pedido.puede_transicionar("CANCELADO"):
            raise ErrorPedidos(f"Transición de estado inválida: {pedido.estado} → CANCELADO.", 422)

        estado_anterior = pedido.estado
        pedido.estado = "CANCELADO"
        pedido.cancelado_motivo = (motivo or "Cancelado")[:200]
        pedido.estado_cambiado_at = ahora_columna()
        self._session.add(
            PedidoHistorialEstado(
                pedido_id=pedido.id, estado_anterior=estado_anterior, estado_nuevo="CANCELADO", usuario_id=actor_id
            )
        )
        self._session.flush()
        if revertir_stock:
            self._revertir_venta(pedido, actor_id)
        self._session.flush()
        return _datos_evento_pedido(pedido, estado_anterior=estado_anterior)
