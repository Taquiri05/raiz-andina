"""Adaptadores SQLAlchemy de la cancelación del cliente y su puente al reembolso de Pagos."""
from contextlib import contextmanager
from typing import Any

from sqlalchemy import select

from app.models.pago import Pago
from app.models.pedido import Pedido
from app.modules.pedidos.application.cancelar_cliente import CredencialesCliente
from app.modules.pedidos.domain.errores import ErrorPedidos

# Mensajes de cara al cliente según el código del reembolso (Pagos).
_MENSAJES = {
    "METODO_NO_REEMBOLSABLE": (
        "Este método de pago no permite reembolso automático. Contacta al restaurante.", 422),
    "ERROR_PASARELA": (
        "No pudimos procesar el reembolso en este momento. Tu pedido no se canceló; inténtalo de nuevo en unos minutos.", 502),
    "REEMBOLSO_RECHAZADO": (
        "El reembolso fue rechazado por la pasarela de pago. Tu pedido no se canceló. Contacta al restaurante.", 422),
    "YA_REEMBOLSADO": ("Este pedido ya fue cancelado y su pago reembolsado.", 409),
    "PAGO_NO_CONFIRMADO": ("El estado del pago cambió. Inténtalo de nuevo.", 409),
    "PEDIDO_NO_CANCELABLE": ("Solo se puede cancelar un pedido en estado 'RECIBIDO'.", 422),
}


class RepositorioCancelacionClienteSql:
    def __init__(self, session: Any) -> None:
        self._session = session

    @contextmanager
    def transaccion(self):
        if self._session().in_transaction():
            self._session.commit()
        with self._session.begin():
            yield

    def pedido_visible_para(self, pedido_id: int, credenciales: CredencialesCliente) -> dict[str, Any] | None:
        pedido = self._session.get(Pedido, pedido_id)
        if pedido is None:
            return None
        if credenciales.usuario_id is not None:
            autorizado = credenciales.rol == "CLIENTE" and pedido.usuario_id == credenciales.usuario_id
        else:
            autorizado = pedido.validar_token_seguimiento(credenciales.token_seguimiento)
        if not autorizado:
            return None
        return {"id": pedido.id, "estado": pedido.estado, "modalidad": pedido.modalidad}

    def pago_online_confirmado(self, pedido_id: int) -> int | None:
        return self._session.execute(
            select(Pago.id).where(Pago.pedido_id == pedido_id, Pago.canal == "ONLINE", Pago.estado == "CONFIRMADO").limit(1)
        ).scalar_one_or_none()


class ReembolsoDePedidoPagos:
    """Llama al servicio de reembolsos de Pagos y traduce sus errores a los de Pedidos."""

    def reembolsar_por_cancelacion(self, pago_id: int) -> dict[str, Any]:
        from app.modules.pagos.domain.reembolso import ORIGEN_CANCELACION_CLIENTE, ErrorReembolso
        from app.modules.pagos.reembolso_bootstrap import crear_servicio_reembolsos

        try:
            return crear_servicio_reembolsos().reembolsar(
                pago_id, origen=ORIGEN_CANCELACION_CLIENTE, exigir_pedido_recibido=True
            )
        except ErrorReembolso as error:
            mensaje, estado = _MENSAJES.get(error.codigo, (error.mensaje, error.status_code))
            raise ErrorPedidos(mensaje, estado, error.codigo) from error
