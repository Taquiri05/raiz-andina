"""Configuración local de Socket.IO sin Redis (ESC-05)."""


def test_pruebas_usan_manager_local_sin_message_queue(app):
    """pytest no requiere Redis: TestingConfig desactiva la cola compartida."""
    from app.extensions import socketio

    assert app.config["SOCKETIO_MESSAGE_QUEUE"] is None
    assert socketio.server.manager.__class__.__name__ == "Manager"


def test_redis_configurado_se_pasa_como_message_queue(app, monkeypatch):
    """Las réplicas reciben la misma cola y canal Redis al inicializarse."""
    from app import extensions

    class SocketFalso:
        def __init__(self):
            self.kwargs = None
            self.eventos = []

        def init_app(self, _app, **kwargs):
            self.kwargs = kwargs

        def on_event(self, nombre, _handler):
            self.eventos.append(nombre)

    socket_falso = SocketFalso()
    monkeypatch.setattr(extensions, "socketio", socket_falso)
    app.config["SOCKETIO_MESSAGE_QUEUE"] = "redis://redis:6379/0"
    app.config["SOCKETIO_REDIS_CHANNEL"] = "prueba_socketio"

    extensions.init_socketio(app)

    assert socket_falso.kwargs["message_queue"] == "redis://redis:6379/0"
    assert socket_falso.kwargs["channel"] == "prueba_socketio"
    assert "connect" in socket_falso.eventos


def test_reinicio_sin_cola_descarta_el_manager_redis_previo(app):
    """Una app de pruebas no hereda la cola de una inicialización anterior."""
    from app import extensions

    app.config["SOCKETIO_MESSAGE_QUEUE"] = "redis://redis:6379/0"
    extensions.init_socketio(app)
    assert extensions.socketio.server.manager.__class__.__name__ == "RedisManager"

    app.config["SOCKETIO_MESSAGE_QUEUE"] = None
    extensions.init_socketio(app)
    assert extensions.socketio.server.manager.__class__.__name__ == "Manager"
