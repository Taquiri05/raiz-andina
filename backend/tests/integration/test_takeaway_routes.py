# =============================================================================
# backend/tests/integration/test_takeaway_routes.py
# Pruebas de integración — endpoints /api/takeaway
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================

import pytest
from datetime import datetime
from app.core.domain.tiempo import ahora_columna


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
