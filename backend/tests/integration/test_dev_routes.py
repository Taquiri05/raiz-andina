# =============================================================================
# backend/tests/integration/test_dev_routes.py
# POST /api/dev/pedidos/:id/confirmar-pago — solo desarrollo/pruebas (Paso 12)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
from app import create_app
from tests.config_produccion import configurar_produccion_de_prueba


class TestForzarPagoConfirmado:
    def test_confirma_el_pago_y_emite_los_eventos_de_kds(
        self, client, session, pedido_pedidos, sede_demo
    ):
        respuesta = client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago")
        assert respuesta.status_code == 200
        assert respuesta.get_json()["estado_pago"] == "CONFIRMADO"

        # El pedido ahora cumple los mismos criterios que un pago real
        # confirmado por webhook: aparece en el tablero de cocina.
        with client.application.app_context():
            from app.services import takeaway_service

            pedidos_kds = takeaway_service.listar_pedidos_cocina(sede_id=sede_demo.id)
            assert pedido_pedidos.id in [p["id"] for p in pedidos_kds]

    def test_es_idempotente(self, client, pedido_pedidos):
        primera = client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago")
        segunda = client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago")
        assert primera.status_code == 200
        assert segunda.status_code == 200

    def test_pedido_inexistente_da_404(self, client):
        respuesta = client.post("/api/dev/pedidos/999999/confirmar-pago")
        assert respuesta.status_code == 404


class TestCorreosDev:
    def test_devuelve_el_ultimo_correo_enviado(self, client, usuario_cliente):
        client.post("/api/auth/recuperar", json={"email": "cliente@prueba.com"})
        respuesta = client.get(
            "/api/dev/correos/ultimo", query_string={"destinatario": "cliente@prueba.com"}
        )
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert datos["destinatario"] == "cliente@prueba.com"
        assert "restablecer-contrasena?token=" in datos["cuerpo"]

    def test_sin_destinatario_da_400_y_sin_correos_da_404(self, client):
        assert client.get("/api/dev/correos/ultimo").status_code == 400
        respuesta = client.get("/api/dev/correos/ultimo", query_string={"destinatario": "x@y.com"})
        assert respuesta.status_code == 404

    def test_correos_no_existe_en_produccion(self, monkeypatch):
        configurar_produccion_de_prueba(monkeypatch)
        app_produccion = create_app("production")
        rutas = {regla.rule for regla in app_produccion.url_map.iter_rules()}
        assert "/api/dev/correos/ultimo" not in rutas
        assert app_produccion.test_client().get("/api/dev/correos/ultimo").status_code == 404


class TestRutaDevNoExpuestaEnProduccion:
    def test_el_blueprint_no_se_registra_en_produccion(self, monkeypatch):
        """
        Blindaje de que este atajo de pruebas nunca queda accesible en el
        entorno productivo (ver nota en app/routes/dev_routes.py), sin
        importar si DEBUG quedó mal configurado.
        """
        configurar_produccion_de_prueba(monkeypatch)
        app_produccion = create_app("production")
        rutas = {regla.rule for regla in app_produccion.url_map.iter_rules()}
        assert not any(ruta.startswith("/api/dev") for ruta in rutas)


class TestSoporteAlertaDemora:
    def test_envejecer_y_ejecutar_la_tarea_genera_la_alerta(self, client, pedido_pedidos):
        client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago")
        sin_demora = client.post("/api/dev/alertas-demora/ejecutar")
        assert sin_demora.get_json() == {"emitidas": 0}

        assert client.post(
            f"/api/dev/pedidos/{pedido_pedidos.id}/envejecer", json={"minutos": 30}
        ).status_code == 200
        assert client.post("/api/dev/alertas-demora/ejecutar").get_json() == {"emitidas": 1}
        assert client.post("/api/dev/alertas-demora/ejecutar").get_json() == {"emitidas": 0}

    def test_envejecer_valida_minutos_y_pedido(self, client, pedido_pedidos):
        url = f"/api/dev/pedidos/{pedido_pedidos.id}/envejecer"
        assert client.post(url, json={"minutos": 0}).status_code == 400
        assert client.post(url, json={"minutos": "5"}).status_code == 400
        assert client.post("/api/dev/pedidos/99999/envejecer", json={"minutos": 5}).status_code == 404
