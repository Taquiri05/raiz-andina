# =============================================================================
# backend/tests/integration/test_takeaway_routes.py
# Pruebas de integración — endpoints /api/takeaway
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================

import pytest
from datetime import datetime
from uuid import uuid4
from app.core.domain.tiempo import ahora_columna
from app.models import Pedido, Sede


class TestCrearPedidoEndpoint:
    """Pruebas para POST /api/takeaway."""

    def test_crear_pedido_exitoso(self, client, platillo_visible):
        """Debe crear pedido y entregar el token opaco una sola vez."""
        respuesta = client.post(
            "/api/takeaway",
            json={
                "cliente_nombre": "Juan Pérez",
                "cliente_contacto": "987654321",
                "items": [{"platillo_id": platillo_visible.id, "cantidad": 2}],
            },
        )
        assert respuesta.status_code == 201
        datos = respuesta.get_json()
        assert "codigo" in datos
        assert datos["codigo"].startswith("RAIZ-")
        assert len(datos["token_seguimiento"]) >= 43
        assert datos["estado"] == "RECIBIDO"

    def test_checkout_invitado_recupera_pedido_y_permite_pagar(self, client, platillo_visible, monkeypatch):
        datos = {
            "cliente_nombre": "Cliente de prueba",
            "cliente_contacto": "987654321",
            "items": [{"platillo_id": platillo_visible.id, "cantidad": 1}],
        }
        clave = {"Idempotency-Key": str(uuid4())}
        primero = client.post("/api/takeaway", json=datos, headers=clave)
        reintento = client.post("/api/takeaway", json=datos, headers=clave)
        assert primero.status_code == reintento.status_code == 201
        pedido = primero.get_json()
        assert reintento.get_json()["id"] == pedido["id"]
        assert reintento.get_json()["token_seguimiento"] == pedido["token_seguimiento"]
        seguimiento = f"/api/pedidos/estado/{pedido['codigo']}"
        token = {"X-Seguimiento-Token": pedido["token_seguimiento"]}
        assert client.get(seguimiento).status_code == 404
        assert client.get(seguimiento, headers=token).get_json()["ultimo_pago"] is None

        monkeypatch.setattr(
            client.application.extensions["pasarela_pago"], "crear_pago",
            lambda **_: {"id": "mp-takeaway-prueba", "exitoso": None, "codigo_error": None},
        )
        pago = client.post(f"/api/pedidos/{pedido['id']}/pagos", headers=token,
                           json={"metodo": "YAPE", "monto": pedido["total"], "token_pago": {"token": "simulado", "payment_method_id": "yape", "installments": 1}})
        assert pago.status_code == 201
        assert pago.get_json()["estado"] == "PENDIENTE"

    def test_checkout_registrado_conserva_al_propietario(self, client, platillo_visible, token_cliente, token_cliente2):
        headers = {**token_cliente, "Idempotency-Key": str(uuid4())}
        respuesta = client.post("/api/takeaway", headers=headers, json={
            "cliente_nombre": "Cliente de prueba",
            "cliente_contacto": "987654321",
            "items": [{"platillo_id": platillo_visible.id, "cantidad": 1}],
        })
        assert respuesta.status_code == 201
        pedido = respuesta.get_json()
        assert pedido["usuario_id"] is not None and "token_seguimiento" not in pedido
        assert pedido["invitado_nombre"] == "Cliente de prueba"
        assert pedido["invitado_telefono"] == "987654321"
        assert pedido["invitado_email"] is None
        seguimiento = f"/api/pedidos/estado/{pedido['codigo']}"
        assert client.get(seguimiento, headers=token_cliente).status_code == 200
        assert client.get(seguimiento, headers=token_cliente2).status_code == 404

    @pytest.mark.parametrize("con_clave", [False, True])
    def test_mozo_solo_seguimiento_propio_y_de_su_sede(
        self, client, platillo_visible, token_mozo, token_mozo2, token_mozo_sede2, con_clave,
    ):
        headers = {"Idempotency-Key": str(uuid4())} if con_clave else {}
        datos = {
            "cliente_nombre": "Destinatario distinto",
            "cliente_contacto": "987654321",
            "items": [{"platillo_id": platillo_visible.id, "cantidad": 1}],
        }
        respuesta = client.post("/api/takeaway", json=datos, headers={**headers, **token_mozo})
        assert respuesta.status_code == 201
        pedido = respuesta.get_json()
        assert pedido["usuario_id"] is not None and "token_seguimiento" not in pedido
        assert pedido["invitado_nombre"] == datos["cliente_nombre"]
        assert pedido["invitado_telefono"] == datos["cliente_contacto"]
        for base in ("/api/pedidos/estado/", "/api/takeaway/estado/"):
            url = base + pedido["codigo"]
            assert client.get(url, headers=token_mozo).status_code == 200
            assert client.get(url, headers=token_mozo2).status_code == 404
            assert client.get(url, headers=token_mozo_sede2).status_code == 404
        assert client.post("/api/takeaway", json=datos, headers=token_mozo_sede2).status_code == 403

    def test_sede_inactiva_rechaza_nuevos_y_recupera_el_checkout_existente(
        self, client, session, sede_demo, platillo_visible,
    ):
        datos = {
            "cliente_nombre": "Destinatario distinto",
            "cliente_contacto": "987654321",
            "items": [{"platillo_id": platillo_visible.id, "cantidad": 1}],
        }
        headers = {"Idempotency-Key": str(uuid4())}
        respuesta = client.post("/api/takeaway", json=datos, headers=headers)
        assert respuesta.status_code == 201
        original = respuesta.get_json()
        with client.application.app_context():
            session.get(Sede, sede_demo.id).activa = False
            session.commit()

        reintento = client.post("/api/takeaway", json=datos, headers=headers)
        assert reintento.status_code == 201
        assert reintento.get_json()["id"] == original["id"]
        assert reintento.get_json()["token_seguimiento"] == original["token_seguimiento"]
        for nueva_clave in ({}, {"Idempotency-Key": str(uuid4())}):
            respuesta = client.post("/api/takeaway", json=datos, headers=nueva_clave)
            assert respuesta.status_code == 409
            assert respuesta.get_json()["codigo"] == "SEDE_INACTIVA"
        with client.application.app_context():
            assert Pedido.query.count() == 1

    def test_crear_pedido_carrito_vacio(self, client):
        """Debe retornar 400 con carrito vacío."""
        respuesta = client.post(
            "/api/takeaway",
            json={
                "cliente_nombre": "Ana Torres",
                "cliente_contacto": "987333444",
                "items": [],
            },
        )
        assert respuesta.status_code == 400

    def test_crear_pedido_platillo_inactivo(self, client, platillo_oculto):
        """Debe retornar 422 con platillo desactivado."""
        respuesta = client.post(
            "/api/takeaway",
            json={
                "cliente_nombre": "Pedro Rojas",
                "cliente_contacto": "912345678",
                "items": [{"platillo_id": platillo_oculto.id, "cantidad": 1}],
            },
        )
        assert respuesta.status_code == 422

    def test_crear_pedido_datos_faltantes(self, client):
        """Debe retornar 400 con datos incompletos."""
        respuesta = client.post("/api/takeaway", json={"cliente_nombre": "Test"})
        assert respuesta.status_code == 400


class TestConsultarEstadoEndpoint:
    """Pruebas para GET /api/takeaway/estado/:codigo."""

    def test_consultar_estado_exitoso(self, client, pedido_takeaway):
        """Debe retornar estado del pedido por código."""
        respuesta = client.get(
            "/api/takeaway/estado/RA-TEST001",
            headers={"X-Seguimiento-Token": pedido_takeaway.token_seguimiento},
        )
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert datos["codigo"] == "RA-TEST001"
        assert datos["estado"] == "RECIBIDO"

    def test_consultar_sin_token_no_revela_si_el_pedido_existe(self, client, pedido_takeaway):
        existente = client.get("/api/takeaway/estado/RA-TEST001")
        inexistente = client.get("/api/takeaway/estado/RA-NOEXISTE")
        assert existente.status_code == inexistente.status_code == 404

    def test_consultar_codigo_inexistente(self, client):
        """Debe retornar 404 con código inexistente."""
        respuesta = client.get("/api/takeaway/estado/RA-NOEXISTE")
        assert respuesta.status_code == 404


class TestListarPedidosEndpoint:
    """Pruebas para GET /api/takeaway."""

    def test_listar_sin_token(self, client):
        """Debe retornar 401 sin token."""
        respuesta = client.get("/api/takeaway")
        assert respuesta.status_code == 401

    def test_listar_con_token_admin(self, client, token_admin, usuario_admin):
        """Admin debe poder listar pedidos."""
        respuesta = client.get("/api/takeaway", headers=token_admin)
        assert respuesta.status_code == 200
        assert isinstance(respuesta.get_json(), list)

    def test_listar_con_filtro_estado(
        self, client, token_admin, usuario_admin, pedido_takeaway
    ):
        """Debe filtrar pedidos por estado."""
        respuesta = client.get("/api/takeaway?estado=RECIBIDO", headers=token_admin)
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert all(p["estado"] == "RECIBIDO" for p in datos)


class TestActualizarEstadoPedidoEndpoint:
    """Pruebas para PATCH /api/takeaway/:id/estado."""

    def test_actualizar_estado_exitoso(
        self, client, token_admin, usuario_admin, pedido_takeaway
    ):
        """Admin debe poder actualizar estado del pedido."""
        with client.application.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.filter_by(codigo="RA-TEST001").first()
            respuesta = client.patch(
                f"/api/takeaway/{pedido.id}/estado",
                headers=token_admin,
                json={"estado": "EN_PREPARACION"},
            )
        assert respuesta.status_code == 200
        assert respuesta.get_json()["estado"] == "EN_PREPARACION"

    def test_actualizar_estado_sin_token(self, client):
        """Debe retornar 401 sin token."""
        respuesta = client.patch(
            "/api/takeaway/1/estado", json={"estado": "EN_PREPARACION"}
        )
        assert respuesta.status_code == 401

    def test_cancelar_pedido_en_preparacion(
        self, client, token_admin, usuario_admin, session, sede_demo
    ):
        """Debe retornar 422 al cancelar pedido en preparación."""
        with client.application.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido(
                codigo="RA-PREP999",
                sede_id=sede_demo.id,
                invitado_nombre="Test",
                invitado_telefono="987000000",
                modalidad="RECOJO",
                estado="EN_PREPARACION",
                estado_pago="PENDIENTE",
                subtotal=20.00,
                descuento=0,
                costo_delivery=0,
                total=20.00,
                estado_cambiado_at=ahora_columna(),
            )
            session.add(pedido)
            session.commit()
            ped_id = pedido.id
            respuesta = client.patch(
                f"/api/takeaway/{ped_id}/estado",
                headers=token_admin,
                json={"estado": "CANCELADO"},
            )
        assert respuesta.status_code == 422
