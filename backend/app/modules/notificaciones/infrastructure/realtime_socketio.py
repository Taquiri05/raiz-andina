"""Adaptador Socket.IO del puerto de publicación en tiempo real."""
from typing import Any


class SocketIORealtimePublisher:
    """Traduce el puerto ``RealtimePublisher`` a la extensión Socket.IO."""

    def __init__(self, socketio_instance) -> None:
        self._socketio = socketio_instance

    def emitir(self, evento: str, datos: dict[str, Any], sala: str) -> None:
        self._socketio.emit(evento, datos, room=sala)
