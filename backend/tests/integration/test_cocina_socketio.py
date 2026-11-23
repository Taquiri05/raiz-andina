# =============================================================================
# backend/tests/integration/test_cocina_socketio.py
# Prueba de integración — RF-KDS-05 / RF-NOT-01/06 (HU-31 CA4): el tablero de
# cocina se actualiza en tiempo real, sin recargar la página.
#
# Igual que test_pedido_socketio.py (Paso 5), usa el `SocketIOTestClient`
# real de flask_socketio en vez de mockear `socketio.emit` — conecta un
# cliente, lo autentica con un JWT real en el handshake y lo une a la room
# de su sede con el evento `unirse_kds`, y
# verifica que los eventos `nuevo_pedido` y `pedido_actualizado` le llegan.
# Todo lo externo a este backend (Mercado Pago) sigue mockeado.
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
from app.extensions import socketio
from app.services import pago_service
from app.services.takeaway_service import cambiar_estado_pedido


def _token_crudo(token_header: dict) -> str:
    return token_header["Authorization"].split(" ")[1]


class TestUnirseAlTableroDeCocina:
    def test_cocina_unida_a_su_sede_recibe_nuevo_pedido_al_confirmarse_el_pago(
        self, app, session, sede_demo, pedido_pedidos, token_cocina, monkeypatch
    ):
        with app.app_context():
            from app.models.pago import Pago

            pago = Pago(
                pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=38.50,
                estado="PENDIENTE", mp_payment_id="chr_kds_1",
            )
            session.add(pago)
            session.commit()

            monkeypatch.setattr(
                app.extensions["pasarela_pago"],
                "consultar_pago",
                lambda payment_id: {"encontrado": True, "exitoso": True, "id": payment_id, "codigo_error": None},
            )
            monkeypatch.setattr(
                app.extensions["pasarela_pago"], "verificar_webhook", lambda **kw: True
            )

            cliente_socket = socketio.test_client(app, auth={"token": _token_crudo(token_cocina)})
            cliente_socket.emit("unirse_kds", {"sede_id": sede_demo.id})
            cliente_socket.get_received()  # limpia el evento de conexión

            pago_service.procesar_webhook_mercadopago(
                {
                    "id": "evt_kds_1",
                    "type": "payment",
                    "data": {"id": "chr_kds_1"},
                }
            )

            recibidos = cliente_socket.get_received()
            nuevos = [e for e in recibidos if e["name"] == "nuevo_pedido"]
            assert len(nuevos) == 1
            assert nuevos[0]["args"][0]["id"] == pedido_pedidos.id
            assert "codigo" in nuevos[0]["args"][0]

            cliente_socket.disconnect()

    def test_cocina_unida_a_su_sede_recibe_pedido_actualizado_al_cambiar_estado(
        self, app, session, sede_demo, pedido_pedidos, token_cocina
    ):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(app, auth={"token": _token_crudo(token_cocina)})
            cliente_socket.emit("unirse_kds", {"sede_id": sede_demo.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION", rol="COCINA")

            recibidos = cliente_socket.get_received()
            eventos = [e for e in recibidos if e["name"] == "pedido_actualizado"]
            assert len(eventos) == 1
            assert eventos[0]["args"][0]["estado"] == "EN_PREPARACION"

            cliente_socket.disconnect()

    def test_admin_sede_tambien_puede_unirse_al_tablero_de_su_sede(
        self, app, session, sede_demo, pedido_pedidos, token_recepcionista
    ):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(
                app, auth={"token": _token_crudo(token_recepcionista)}
            )
            cliente_socket.emit("unirse_kds", {"sede_id": sede_demo.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION", rol="ADMIN_SEDE")

            recibidos = cliente_socket.get_received()
            eventos = [e for e in recibidos if e["name"] == "pedido_actualizado"]
            assert len(eventos) == 1

            cliente_socket.disconnect()

    def test_rol_no_autorizado_no_se_une_al_tablero(
        self, app, sede_demo, token_cliente, pedido_pedidos, session
    ):
        """RN-15: un CLIENTE no puede unirse al tablero de cocina de ninguna sede."""
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(app, auth={"token": _token_crudo(token_cliente)})
            cliente_socket.emit("unirse_kds", {"sede_id": sede_demo.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION", rol="ADMIN_SEDE")

            recibidos = cliente_socket.get_received()
            eventos = [e for e in recibidos if e["name"] == "pedido_actualizado"]
            assert eventos == []

            cliente_socket.disconnect()

    def test_sede_distinta_a_la_del_token_no_se_une(
        self, app, sede_demo, sede_otra, token_admin_sede2, pedido_pedidos, session
    ):
        """ESC-09: un ADMIN_SEDE de otra sede no puede unirse a esta room."""
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(
                app, auth={"token": _token_crudo(token_admin_sede2)}
            )
            # admin_sede2 pertenece a sede_otra; pide unirse a sede_demo.
            cliente_socket.emit("unirse_kds", {"sede_id": sede_demo.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION", rol="ADMIN_SEDE")

            recibidos = cliente_socket.get_received()
            eventos = [e for e in recibidos if e["name"] == "pedido_actualizado"]
            assert eventos == []

            cliente_socket.disconnect()

    def test_super_admin_se_une_a_cualquier_sede(
        self, app, sede_otra, token_admin, pedido_pedidos_otra_sede, session
    ):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos_otra_sede.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(app, auth={"token": _token_crudo(token_admin)})
            cliente_socket.emit("unirse_kds", {"sede_id": sede_otra.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido_pedidos_otra_sede.id, "EN_PREPARACION", rol="SUPER_ADMIN")

            recibidos = cliente_socket.get_received()
            eventos = [e for e in recibidos if e["name"] == "pedido_actualizado"]
            assert len(eventos) == 1

            cliente_socket.disconnect()

    def test_dejar_kds_deja_de_recibir_eventos(
        self, app, session, sede_demo, pedido_pedidos, token_cocina
    ):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cliente_socket = socketio.test_client(app, auth={"token": _token_crudo(token_cocina)})
            cliente_socket.emit("unirse_kds", {"sede_id": sede_demo.id})
            cliente_socket.emit("dejar_kds", {"sede_id": sede_demo.id})
            cliente_socket.get_received()

            cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION", rol="COCINA")

            recibidos = cliente_socket.get_received()
            eventos = [e for e in recibidos if e["name"] == "pedido_actualizado"]
            assert eventos == []

            cliente_socket.disconnect()
