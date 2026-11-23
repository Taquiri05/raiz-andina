"""Puertos que conectan Notificaciones con autenticación, pedidos y Socket.IO."""
from typing import Any, Protocol

from app.modules.notificaciones.domain.salas import ContextoRealtime, EntradaParaSala, PedidoParaSala


class AutenticadorRealtime(Protocol):
    def autenticar_jwt(self, token: str) -> ContextoRealtime | None: ...

    def autenticar_invitado(
        self, codigo: str, token_seguimiento: str
    ) -> ContextoRealtime | None: ...

    def autenticar_invitado_reserva(
        self, codigo: str, token_reserva: str
    ) -> ContextoRealtime | None: ...

    def autenticar_invitado_lista_espera(
        self, entrada_id: int, token: str
    ) -> ContextoRealtime | None: ...


class RepositorioListaEsperaRealtime(Protocol):
    def obtener_entrada_para_sala(self, entrada_id: int) -> EntradaParaSala | None: ...


class RepositorioPedidosRealtime(Protocol):
    def obtener_pedido_para_sala(self, pedido_id: int) -> PedidoParaSala | None: ...

    def obtener_pedido_para_kds(self, pedido_id: int) -> dict[str, Any] | None: ...


class RealtimePublisher(Protocol):
    def emitir(self, evento: str, datos: dict[str, Any], sala: str) -> None: ...
