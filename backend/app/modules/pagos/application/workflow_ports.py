"""Puertos específicos de creación, webhook y conciliación de Pagos."""
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol

from .ports import PagoPendiente, PedidoDePago, RepositorioPagos


class UsuarioDePago(Protocol):
    """Dato de usuario requerido para obtener el correo de cobro."""

    email: str | None


class EventoWebhook(Protocol):
    """Resultado persistido de una notificación del proveedor."""

    payload: dict[str, Any]
    procesado: bool
    error: str | None


class RepositorioPedidosPago(Protocol):
    """Pedidos que se pueden cobrar mediante la aplicación."""

    def obtener_para_cobro(self, pedido_id: int) -> PedidoDePago | None:
        """Serializa la reserva de nuevos intentos por pedido."""

    def plazo_pago_minutos(self) -> int:
        """Plazo de cobro a distancia configurado en Pedidos."""

    def obtener(self, pedido_id: int) -> PedidoDePago | None:
        """Busca el pedido cuyo total define el cobro."""


class RepositorioUsuariosPago(Protocol):
    """Usuarios necesarios para completar el correo de cobro."""

    def obtener(self, usuario_id: int) -> UsuarioDePago | None:
        """Busca el dueño autenticado del pedido."""


class RepositorioWebhooksPago(Protocol):
    """Persistencia idempotente de eventos externos de pago."""

    def obtener(self, evento_id: str) -> EventoWebhook | None:
        """Lee un evento registrado sin bloquearlo."""

    def registrar_si_nuevo(
        self, evento_id: str, tipo: str, payload: dict[str, Any], error: str | None
    ) -> bool:
        """Registra el evento o informa la colisión de su UQ."""

    def obtener_para_actualizar(self, evento_id: str) -> EventoWebhook | None:
        """Bloquea el evento al guardar su resultado."""


class RepositorioOperativoPagos(RepositorioPagos, Protocol):
    """Extensión del repositorio para crear y conciliar intentos."""

    def crear_intento(
        self,
        *,
        pedido_id: int,
        metodo: str,
        monto: Decimal,
        mp_payment_id: str | None,
        exitoso: bool | None,
        codigo_error: str | None,
    ) -> PagoPendiente:
        """Prepara un intento para el commit de la UoW."""

    def pendiente_del_pedido(self, pedido_id: int) -> PagoPendiente | None:
        """Lee el intento activo del pedido."""

    def serializar(self, pago: PagoPendiente) -> dict[str, Any]:
        """Convierte el intento al contrato HTTP vigente."""

    def obtener_por_id_para_actualizar(self, pago_id: int) -> PagoPendiente | None:
        """Bloquea un intento interno."""

    def listar_pendientes_para_conciliar(
        self, limite: datetime, max_intentos: int
    ) -> list[int]:
        """Enumera intentos que aún pueden consultarse al proveedor."""

    def intento_pendiente_por_codigo(self, codigo_pedido: str) -> PagoPendiente | None:
        """Último intento en línea pendiente de un pedido, si existe."""


class LimitadorFrecuencia(Protocol):
    """Permite como máximo una operación por clave dentro de una ventana."""

    def permitir(self, clave: str, ventana_segundos: int) -> bool:
        """True si la operación puede ejecutarse ahora; registra el uso."""
