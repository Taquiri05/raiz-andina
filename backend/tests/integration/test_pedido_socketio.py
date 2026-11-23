# =============================================================================
# backend/tests/integration/test_pedido_socketio.py
# Pruebas de integración — seguimiento Socket.IO autorizado (ESC-09).
# =============================================================================
from app.extensions import socketio
from app.services.takeaway_service import cambiar_estado_pedido


def _token_crudo(token_header: dict) -> str:
    return token_header["Authorization"].split(" ", 1)[1]


def _auth_invitado(pedido) -> dict:
    return {
        "pedido_codigo": pedido.codigo,
        "seguimiento_token": pedido.token_seguimiento,
    }


class TestSeguimientoPedidoEnTiempoReal:
    def test_invitado_autorizado_recibe_el_cambio_de_estado(
        self, app, session, pedido_pedidos
    ):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = db_pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(app, auth=_auth_invitado(pedido_pedidos))
            assert cliente_socket.is_connected()
            cliente_socket.emit("seguir_pedido", {"pedido_id": db_pedido.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(db_pedido.id, "EN_PREPARACION")

            recibidos = cliente_socket.get_received()
            eventos = [e for e in recibidos if e["name"] == "pedido_actualizado"]
            assert len(eventos) == 1
            assert eventos[0]["args"][0]["estado"] == "EN_PREPARACION"
            assert eventos[0]["args"][0]["pedido_id"] == db_pedido.id
            cliente_socket.disconnect()

    def test_invitado_no_autorizado_no_recibe_eventos_de_otro_pedido(
        self, app, session, pedido_pedidos, pedido_pedidos_otra_sede
    ):
        """Un token válido de un pedido no permite suscribirse a otro (ESC-09)."""
        with app.app_context():
            from app.models.pedido import Pedido

            pedido_ajeno = Pedido.query.get(pedido_pedidos_otra_sede.id)
            pedido_ajeno.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(app, auth=_auth_invitado(pedido_pedidos))
            cliente_socket.emit("seguir_pedido", {"pedido_id": pedido_ajeno.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido_ajeno.id, "EN_PREPARACION")

            eventos = [
                e for e in cliente_socket.get_received() if e["name"] == "pedido_actualizado"
            ]
            assert eventos == []
            cliente_socket.disconnect()

    def test_admin_sede_de_otra_sede_no_se_une_al_pedido_ajeno(
        self, app, session, pedido_pedidos, token_admin_sede2
    ):
        """ADMIN_SEDE solo puede seguir pedidos de su propia sede (ESC-09)."""
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(
                app, auth={"token": _token_crudo(token_admin_sede2)}
            )
            cliente_socket.emit("seguir_pedido", {"pedido_id": pedido.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido.id, "EN_PREPARACION")

            eventos = [
                e for e in cliente_socket.get_received() if e["name"] == "pedido_actualizado"
            ]
            assert eventos == []
            cliente_socket.disconnect()

    def test_cliente_autenticado_solo_puede_seguir_su_pedido(
        self, app, session, pedido_pedidos_cliente, token_cliente
    ):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos_cliente.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(
                app, auth={"token": _token_crudo(token_cliente)}
            )
            cliente_socket.emit("seguir_pedido", {"pedido_id": pedido.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido.id, "EN_PREPARACION")

            eventos = [
                e for e in cliente_socket.get_received() if e["name"] == "pedido_actualizado"
            ]
            assert len(eventos) == 1
            cliente_socket.disconnect()

    def test_handshake_sin_credenciales_es_rechazado(self, app):
        cliente_socket = socketio.test_client(app)
        assert not cliente_socket.is_connected()

    def test_dejar_pedido_deja_de_recibir_eventos(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(app, auth=_auth_invitado(pedido_pedidos))
            cliente_socket.emit("seguir_pedido", {"pedido_id": pedido.id})
            cliente_socket.emit("dejar_pedido", {"pedido_id": pedido.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido.id, "EN_PREPARACION")

            eventos = [
                e for e in cliente_socket.get_received() if e["name"] == "pedido_actualizado"
            ]
            assert eventos == []
            cliente_socket.disconnect()
