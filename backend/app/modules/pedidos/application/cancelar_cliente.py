"""Cancelación del pedido por el cliente (HU-24, RF-PED-10, RN-05), con reembolso automático si ya pagó.

Solo pedidos RECIBIDO del propio cliente (o del invitado con su token) y que no sean EN_MESA. Si hay un pago
ONLINE confirmado, primero se reembolsa y SOLO si la pasarela acepta se cancela el pedido, en la misma
transacción (lo hace el servicio de reembolsos de Pagos, con el orden de bloqueos pago → pedido).
"""
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from app.modules.pedidos.domain.errores import ErrorPedidos

MENSAJE_SOLO_RECIBIDO = "Solo se puede cancelar un pedido en estado 'RECIBIDO'."


@dataclass(frozen=True)
class CredencialesCliente:
    usuario_id: int | None = None
    rol: str | None = None
    token_seguimiento: str | None = None


class RepositorioCancelacionCliente(Protocol):
    def transaccion(self) -> AbstractContextManager[None]: ...

    def pedido_visible_para(self, pedido_id: int, credenciales: CredencialesCliente) -> dict[str, Any] | None:
        """Lectura SIN bloqueo; None si no existe, es ajeno o no es de un cliente/invitado (404 uniforme)."""

    def pago_online_confirmado(self, pedido_id: int) -> int | None: ...


class CancelacionDePedido(Protocol):
    def cancelar(
        self, pedido_id: int, motivo: str, actor_id: int | None, revertir_stock: bool, exigir_estado: str | None = None
    ) -> dict[str, Any]: ...


class ReembolsoDePedido(Protocol):
    def reembolsar_por_cancelacion(self, pago_id: int) -> dict[str, Any]:
        """Reembolsa y cancela (origen «cancelacion_cliente»). Lanza ErrorPedidos con mensaje de cara al cliente."""


@dataclass(slots=True)
class CancelarPedidoCliente:
    repositorio: RepositorioCancelacionCliente
    cancelacion: CancelacionDePedido
    reembolsos: ReembolsoDePedido
    publicar: Callable[[str, dict[str, Any]], None]
    # V18: tras el commit de la cancelación, anula en origen los pagos pendientes (best-effort, nunca lanza).
    anular_pagos_pendientes: Callable[[int], None] | None = None

    def ejecutar(self, pedido_id: int, credenciales: CredencialesCliente) -> dict[str, Any]:
        pedido = self.repositorio.pedido_visible_para(pedido_id, credenciales)
        if pedido is None or pedido["modalidad"] == "EN_MESA":
            raise ErrorPedidos("Pedido no encontrado.", 404)  # mismo 404 que un pedido ajeno o inexistente
        if pedido["estado"] != "RECIBIDO":
            raise ErrorPedidos(MENSAJE_SOLO_RECIBIDO, 422)

        pago_id = self.repositorio.pago_online_confirmado(pedido_id)
        if pago_id is not None:
            resultado = self.reembolsos.reembolsar_por_cancelacion(pago_id)
            return {"id": pedido_id, "estado": "CANCELADO", "reembolsado": True, "pedido": resultado["pedido"]}

        # Sin pago (o con pago pendiente/fallido): se cancela como hoy, sin reembolso.
        with self.repositorio.transaccion():
            evento = self.cancelacion.cancelar(
                pedido_id, "Cancelado por el cliente", credenciales.usuario_id, True, exigir_estado="RECIBIDO"
            )
        self.publicar("pedido_estado_cambiado", evento)
        if self.anular_pagos_pendientes is not None:
            self.anular_pagos_pendientes(pedido_id)
        return {"id": pedido_id, "estado": "CANCELADO", "reembolsado": False}
